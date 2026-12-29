package dev.throughput.world;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Map;
import java.util.PriorityQueue;
import java.util.concurrent.ConcurrentHashMap;
import net.minecraft.world.phys.shapes.BooleanOp;
import net.minecraft.world.phys.shapes.Shapes;
import net.minecraft.world.phys.shapes.VoxelShape;
import org.joml.Matrix4f;
import org.joml.Vector3f;

/**
 * What of a machine stops whoever walks into it: its drawn body, to an eighth of a block, so that one stands where one
 * sees it stand and walks under what is open. Two things are filled besides. Where a player does not fit in, such as
 * between two pipes, for nobody sees that they are stopped a hand's breadth early, and the shapes stay plain. And what one
 * could fall into and not climb out of.
 *
 * <p>All of it is worked out once for a kind of machine. {@link Volume} says which blocks it stands in and what one can
 * point at; only what lies in these can stop anybody.
 */
final class Hull {
	/** Steps of the grid to a block: a unit of the models. */
	static final int FINE = ModelBox.UNITS / Scale.BLOCKS_PER_TILE;
	/** What a player needs, 0.6 blocks by 1.8, in whole steps. */
	static final int WIDE = (int) Math.ceil(0.6 * FINE);
	static final int TALL = (int) Math.ceil(1.8 * FINE);
	/** How high one jumps, a little less than the game's 1.25 blocks. */
	static final int LEAP = 9 * FINE / 8;
	/** What is no deeper and no wider than this in a wall counts as flat. */
	private static final int SHALLOW = FINE / 4;
	private static final int NARROW = 3 * FINE / 2;
	/** Around the machine, for somebody who stands beside it. */
	private static final int EDGE = WIDE + 1;
	/** As wires and aerials: one walks through them. */
	private static final float WIRE = 0.6f;
	private static final int NEVER = Integer.MAX_VALUE;
	private static final int CELLS = FINE * FINE * FINE;
	/** Of the same bits there is one shape for all machines. */
	private static final Map<Bits, VoxelShape> SHAPES = new ConcurrentHashMap<>();

	/** The steps in a block that are solid. */
	private record Bits(long[] of) {
		@Override
		public boolean equals(Object o) {
			return o instanceof Bits b && Arrays.equals(this.of, b.of);
		}

		@Override
		public int hashCode() {
			return Arrays.hashCode(this.of);
		}
	}

	/** In blocks, the machine facing north. */
	private final int w;
	private final int d;
	private final int up;
	/** By quarter turns, then z, x and height in blocks. */
	private final VoxelShape[][] turned = new VoxelShape[4][];

	Hull(Grid g) {
		this.w = g.w;
		this.d = g.d;
		this.up = g.up;

		for (int i = 0; i < 4; i++) {
			this.turned[i] = shapes(g, i);
		}
	}

	/** Whether the machine has a block there. */
	@FunctionalInterface
	interface Stands {
		boolean at(int x, int up, int z);
	}

	/** The room about a machine, in steps, while its hull is worked out. */
	static final class Grid {
		/** In blocks. */
		private final int w;
		private final int d;
		private final int up;
		/** In steps, the edge included. */
		private final int nx;
		private final int nz;
		private final int ny;
		/** Upwards first, then along x, then along z. */
		private final byte[] solid;
		private final boolean[] real;

		/**
		 * What is drawn, and no more.
		 *
		 * @param w its width facing north, in blocks, and {@code d} its depth
		 * @param boxes on that footprint, in the models' units
		 */
		Grid(int w, int d, List<ModelBox> boxes, Stands stands) {
			this.w = w;
			this.d = d;
			int high = 0;

			for (int i = 0; i < w * d * Volume.LEVELS; i++) {
				int y = i % Volume.LEVELS;
				high = y >= high && stands.at(i / Volume.LEVELS % w, y, i / Volume.LEVELS / w) ? y + 1 : high;
			}

			this.up = high;
			this.nx = w * FINE + 2 * EDGE;
			this.nz = d * FINE + 2 * EDGE;
			this.ny = high * FINE + LEAP + 1;
			this.solid = new byte[this.nx * this.nz * this.ny];
			this.real = new boolean[w * d * high];

			for (int i = 0; i < this.real.length; i++) {
				this.real[i] = stands.at(i / high % w, i % high, i / high / w);
			}

			boxes.forEach(this::fill);
			only();
		}

		/** Fills where nobody fits in, and where nobody gets out again. */
		Grid closed() {
			close(true);
			only();
			List<int[]> left = trapped();

			// A step can have been cut off at the machine's outline, or somebody beside it stands where it would have to be. Then
			// the hollow itself is filled.
			for (int i = 0; i < 4 && !left.isEmpty(); i++) {
				for (int[] p : left) {
					for (int k = 0; k < WIDE * WIDE; k++) {
						this.solid[index(p[0] + EDGE + k % WIDE, p[1], p[2] + EDGE + k / WIDE)] = 1;
					}
				}

				only();
				close(false);
				only();
				left = trapped();
			}

			return this;
		}

		private int index(int x, int y, int z) {
			return (z * this.nx + x) * this.ny + y;
		}

		/** Whether a step is solid, counted from the corner of the footprint facing north. */
		boolean solid(int x, int y, int z) {
			x += EDGE;
			z += EDGE;
			return y < 0 || x >= 0 && z >= 0 && x < this.nx && z < this.nz && y < this.ny && this.solid[index(x, y, z)] != 0;
		}

		/** To the nearest step, but one thick at the least. */
		private void fill(ModelBox b) {
			int thin = 0;

			for (int k = 0; k < 3; k++) {
				thin += Math.abs(b.to()[k] - b.from()[k]) < WIRE ? 1 : 0;
			}

			if (thin > 1) {
				return;
			}

			float[] all = b.bounds();
			int[] from = new int[3];
			int[] to = new int[3];

			for (int k = 0; k < 3; k++) {
				from[k] = Math.round(all[k]);
				to[k] = Math.round(all[k + 3]);

				if (from[k] >= to[k]) {
					from[k] = (int) Math.floor((all[k] + all[k + 3]) / 2);
					to[k] = from[k] + 1;
				}
			}

			float[] slack = new float[3];

			for (int k = 0; k < 3; k++) {
				// A plate that lies askew must not fall between the middles of the steps.
				slack[k] = Math.max(0, 0.5f - Math.abs(b.to()[k] - b.from()[k]) / 2);
			}

			Matrix4f back = b.turn() == null ? null : new Matrix4f(b.turn()).invert();
			Vector3f p = new Vector3f();

			for (int z = Math.max(from[2], 0); z < Math.min(to[2], this.d * FINE); z++) {
				for (int x = Math.max(from[0], 0); x < Math.min(to[0], this.w * FINE); x++) {
					for (int y = Math.max(from[1], 0); y < Math.min(to[1], this.up * FINE); y++) {
						if (back != null) {
							back.transformPosition(x + 0.5f, y + 0.5f, z + 0.5f, p);

							if (p.x < b.from()[0] - slack[0] || p.x > b.to()[0] + slack[0] || p.y < b.from()[1] - slack[1] || p.y > b.to()[1] + slack[1]
									|| p.z < b.from()[2] - slack[2] || p.z > b.to()[2] + slack[2]) {
								continue;
							}
						}

						this.solid[index(x + EDGE, y, z + EDGE)] = 1;
					}
				}
			}
		}

		/** Leaves only what lies in a block of the machine's. */
		private void only() {
			for (int z = 0; z < this.d * FINE; z++) {
				for (int x = 0; x < this.w * FINE; x++) {
					for (int up = 0; up < this.up; up++) {
						if (!this.real[(z / FINE * this.w + x / FINE) * this.up + up]) {
							int at = index(x + EDGE, up * FINE, z + EDGE);
							Arrays.fill(this.solid, at, at + FINE, (byte) 0);
						}
					}
				}
			}
		}

		private void close(boolean smooth) {
			byte[] taken = places();

			if (smooth) {
				smooth(taken, (byte) 0);
				smooth(taken, (byte) 1);
			}

			escape(taken);
			// What is left for a body, wherever it may stand, stays free.
			Arrays.fill(this.solid, (byte) 1);
			byte[] free = new byte[taken.length];

			for (int i = 0; i < free.length; i++) {
				free[i] = (byte) (1 - taken[i]);
			}

			spread(free, 1, TALL, 1);
			spread(free, this.ny, WIDE, 1);
			spread(free, this.ny * this.nx, WIDE, 1);

			for (int i = 0; i < free.length; i++) {
				this.solid[i] = (byte) (1 - free[i]);
			}
		}

		/**
		 * So that one gets along beside a machine without being held up by each rib and handle of it: what lies back from a
		 * wall by {@link #SHALLOW} at most, over less than {@link #NARROW}, becomes one with the wall. With {@code of} 0 that
		 * is a place somebody could stand in, with 1 one where something sticks out. A player's eyes are farther from their
		 * sides than that, so that they never see the inside of it.
		 */
		private void smooth(byte[] taken, byte of) {
			int[] steps = {this.ny, this.ny * this.nx};
			int[] lengths = {this.nx, this.nz};
			byte[] narrow = new byte[taken.length];

			for (int k = 0; k < 2; k++) {
				int along = steps[k];
				int in = steps[1 - k];
				Arrays.fill(narrow, (byte) 0);

				for (int line = 0; line < this.ny * lengths[1 - k]; line++) {
					int start = line % this.ny + line / this.ny * in;
					int last = -NARROW - 1;

					for (int i = 0, at = start; i < lengths[k]; i++, at += along) {
						if (taken[at] != of) {
							for (int b = i - last <= NARROW ? last + 1 : i; b < i; b++) {
								narrow[start + b * along] = 1;
							}

							last = i;
						}
					}
				}

				for (int line = 0; line < this.ny * lengths[k]; line++) {
					int start = line % this.ny + line / this.ny * along;

					for (int i = 1; i < lengths[1 - k] - 1; i++) {
						if (narrow[start + i * in] == 0) {
							continue;
						}

						int from = i;

						while (i < lengths[1 - k] - 1 && narrow[start + i * in] != 0) {
							i++;
						}

						// Behind it is the wall: not where there is a way through.
						if (i - from <= SHALLOW && (taken[start + (from - 1) * in] != of || taken[start + i * in] != of)) {
							for (int b = from; b < i; b++) {
								taken[start + b * in] = (byte) (1 - of);
							}
						}
					}
				}
			}
		}

		/** For each step, whether a body whose least corner is there would be in something. */
		private byte[] places() {
			byte[] taken = this.solid.clone();
			spread(taken, 1, TALL, -1);
			spread(taken, this.ny, WIDE, -1);
			spread(taken, this.ny * this.nx, WIDE, -1);
			return taken;
		}

		/** Carries what is set as far as {@code n} steps reach, itself included, up or down one of the three ways. */
		private void spread(byte[] all, int step, int n, int way) {
			int length = step == 1 ? this.ny : step == this.ny ? this.nx : this.nz;

			for (int start = 0; start < all.length; start++) {
				if (start / step % length != 0) {
					start += step * (length - 1) - 1;
					continue;
				}

				int left = 0;

				for (int i = 0, at = way > 0 ? start : start + (length - 1) * step; i < length; i++, at += way * step) {
					left = all[at] != 0 ? n : left - 1;
					all[at] = (byte) (left > 0 ? 1 : 0);
				}
			}
		}

		/**
		 * Raises the ground of every place from which nobody gets back to the edge by walking, falling and jumping, until they
		 * do. {@code taken} is by the least corner of a body.
		 */
		private void escape(byte[] taken) {
			int columns = this.nx * this.nz;
			int[] first = new int[columns + 1];
			int[] from = new int[columns * 2];
			int[] to = new int[columns * 2];
			int runs = 0;

			for (int c = 0; c < columns; c++) {
				first[c] = runs;

				for (int y = 0; y < this.ny; y++) {
					if (taken[c * this.ny + y] == 0) {
						int start = y;

						while (y < this.ny && taken[c * this.ny + y] == 0) {
							y++;
						}

						if (runs == from.length) {
							from = Arrays.copyOf(from, runs * 2);
							to = Arrays.copyOf(to, runs * 2);
						}

						from[runs] = start;
						to[runs++] = y == this.ny ? NEVER : y - 1;
					}
				}
			}

			first[columns] = runs;
			int[] stand = new int[runs];
			Arrays.fill(stand, NEVER);
			int[] column = new int[runs];
			boolean[] settled = new boolean[runs];
			// By how much the ground has to be raised, and then where.
			PriorityQueue<Long> next = new PriorityQueue<>();

			for (int c = 0; c < columns; c++) {
				Arrays.fill(column, first[c], first[c + 1], c);
				int x = c % this.nx;
				int z = c / this.nx;

				// Beside the footprint, where a body is on the ground and in nothing.
				if (x == 0 || z == 0 || x >= this.nx - EDGE || z >= this.nz - EDGE) {
					stand[first[c]] = 0;
					next.add((long) first[c]);
				}
			}

			int[] ways = {-1, 1, -this.nx, this.nx};

			// Each place is settled once, those first that need the least: were one to lean on a place that leans on it, one
			// would climb through thin air.
			while (!next.isEmpty()) {
				int s = (int) (long) next.remove();

				if (settled[s]) {
					continue;
				}

				settled[s] = true;
				int c = column[s];

				for (int k = 0; k < 4; k++) {
					int o = c + ways[k];

					if (o < 0 || o >= columns || k < 2 && o / this.nx != c / this.nx) {
						continue;
					}

					for (int r = first[o]; r < first[o + 1]; r++) {
						int at = Math.max(from[r], stand[s] - LEAP);

						// Has to get as high as it stands over there, and under both ceilings.
						if (!settled[r] && at < stand[r] && Math.max(at, stand[s]) <= Math.min(to[r], to[s]) && (at == from[r] || holds(o, at - 1))) {
							stand[r] = at;
							next.add((long) (at - from[r]) << 32 | r);
						}
					}
				}
			}

			for (int c = 0; c < columns; c++) {
				for (int r = first[c]; r < first[c + 1]; r++) {
					int end = to[r] == NEVER ? this.ny : to[r] + 1;
					Arrays.fill(taken, c * this.ny + from[r], c * this.ny + Math.min(end, stand[r]), (byte) 1);
				}
			}
		}

		/** Whether a step can be put under a body there: some of it has to lie in a block of the machine's, for all else is cut off. */
		private boolean holds(int column, int y) {
			int x = column % this.nx - EDGE;
			int z = column / this.nx - EDGE;

			for (int i = 0; i < 4; i++) {
				int cx = Math.floorDiv(x + (i & 1) * (WIDE - 1), FINE);
				int cz = Math.floorDiv(z + (i >> 1) * (WIDE - 1), FINE);

				if (cx >= 0 && cz >= 0 && cx < this.w && cz < this.d && y / FINE < this.up && this.real[(cz * this.w + cx) * this.up + y / FINE]) {
					return true;
				}
			}

			return false;
		}

		/** The places somebody gets to, from beside it or from above, and does not get away from. */
		int traps() {
			return trapped().size();
		}

		/** Each as x, y, z in steps from the corner of the footprint. */
		List<int[]> trapped() {
			byte[] taken = places();
			byte[] raised = taken.clone();
			escape(raised);
			byte[] got = new byte[taken.length];
			int[] queue = new int[taken.length];
			int n = 0;

			for (int c = 0; c < this.nx * this.nz; c++) {
				for (int y = this.ny - 1; y >= 0 && taken[c * this.ny + y] == 0; y--) {
					got[c * this.ny + y] = 1;
					queue[n++] = c * this.ny + y;
				}
			}

			List<int[]> traps = new ArrayList<>();

			for (int i = 0; i < n; i++) {
				int at = queue[i];
				int y = at % this.ny;
				int x = at / this.ny % this.nx;
				int z = at / this.ny / this.nx;
				boolean stands = y == 0 || taken[at - 1] != 0;

				if (raised[at] != 0) {
					traps.add(new int[] {x - EDGE, y, z - EDGE});
				}

				// A jump goes up here and over at the height it gets to.
				for (int up = 0; up <= (stands ? LEAP : 0) && y + up < this.ny && taken[at + up] == 0; up++) {
					int[] to = {x > 0 ? at + up - this.ny : -1, x < this.nx - 1 ? at + up + this.ny : -1, z > 0 ? at + up - this.ny * this.nx : -1,
							z < this.nz - 1 ? at + up + this.ny * this.nx : -1, y > 0 ? at - 1 : -1};

					for (int o : to) {
						if (o >= 0 && taken[o] == 0 && got[o] == 0) {
							got[o] = 1;
							queue[n++] = o;
						}
					}
				}
			}

			return traps;
		}
	}

	/** Blocks it is high. */
	int up() {
		return this.up;
	}

	/** What stops one in a block over its footprint, as the machine stands turned; the block counted as it stands in the world. */
	VoxelShape at(int turns, int x, int up, int z) {
		int across = (turns & 1) == 0 ? this.w : this.d;
		int deep = (turns & 1) == 0 ? this.d : this.w;
		return x < 0 || z < 0 || up < 0 || x >= across || z >= deep || up >= this.up ? Shapes.empty() : this.turned[turns][(z * across + x) * this.up + up];
	}

	private VoxelShape[] shapes(Grid g, int turns) {
		int across = (turns & 1) == 0 ? this.w : this.d;
		int deep = (turns & 1) == 0 ? this.d : this.w;
		VoxelShape[] out = new VoxelShape[across * deep * this.up];

		for (int i = 0; i < out.length; i++) {
			int bx = i / this.up % across * FINE;
			int bz = i / this.up / across * FINE;
			int by = i % this.up * FINE;
			long[] bits = new long[(CELLS + 63) / 64];

			for (int k = 0; k < CELLS; k++) {
				int x = bx + k / FINE % FINE;
				int z = bz + k / FINE / FINE;
				int mx = turns == 0 ? x : turns == 1 ? z : turns == 2 ? this.w * FINE - 1 - x : this.w * FINE - 1 - z;
				int mz = turns == 0 ? z : turns == 1 ? this.d * FINE - 1 - x : turns == 2 ? this.d * FINE - 1 - z : x;

				if (g.solid(mx, by + k % FINE, mz)) {
					bits[k >> 6] |= 1L << (k & 63);
				}
			}

			out[i] = SHAPES.computeIfAbsent(new Bits(bits), Hull::shape);
		}

		return out;
	}

	/** Put together from boxes as large as they get. */
	private static VoxelShape shape(Bits bits) {
		long[] left = bits.of.clone();
		VoxelShape out = Shapes.empty();

		for (int i = 0; i < CELLS; i++) {
			if (!has(left, i)) {
				continue;
			}

			int y = i % FINE;
			int x = i / FINE % FINE;
			int z = i / FINE / FINE;
			int y1 = y + 1;
			int x1 = x + 1;
			int z1 = z + 1;

			while (y1 < FINE && full(left, x, y1, z, x1, y1 + 1, z1)) {
				y1++;
			}

			while (x1 < FINE && full(left, x1, y, z, x1 + 1, y1, z1)) {
				x1++;
			}

			while (z1 < FINE && full(left, x, y, z1, x1, y1, z1 + 1)) {
				z1++;
			}

			for (int c = z; c < z1; c++) {
				for (int a = x; a < x1; a++) {
					for (int b = y; b < y1; b++) {
						int at = (c * FINE + a) * FINE + b;
						left[at >> 6] &= ~(1L << (at & 63));
					}
				}
			}

			out = Shapes.joinUnoptimized(out, Shapes.box(x / (double) FINE, y / (double) FINE, z / (double) FINE, x1 / (double) FINE, y1 / (double) FINE, z1 / (double) FINE), BooleanOp.OR);
		}

		// The game knows a full block and an empty one by their being these two.
		return out.isEmpty() ? Shapes.empty() : Arrays.stream(bits.of).allMatch(l -> l == -1) ? Shapes.block() : out;
	}

	private static boolean has(long[] bits, int i) {
		return (bits[i >> 6] >>> (i & 63) & 1) != 0;
	}

	private static boolean full(long[] bits, int x0, int y0, int z0, int x1, int y1, int z1) {
		for (int z = z0; z < z1; z++) {
			for (int x = x0; x < x1; x++) {
				for (int y = y0; y < y1; y++) {
					if (!has(bits, (z * FINE + x) * FINE + y)) {
						return false;
					}
				}
			}
		}

		return true;
	}

	/** For tests: different shapes there are so far. */
	static int kinds() {
		return SHAPES.size();
	}
}
