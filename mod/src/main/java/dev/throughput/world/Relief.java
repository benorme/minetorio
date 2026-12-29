package dev.throughput.world;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import java.util.Arrays;
import org.jspecify.annotations.Nullable;

/**
 * The lie of the land in one sim chunk: how deep its lakes are, where their
 * shores run and, past the edge of what the core knows, what hills and seas go
 * on from there. All of it follows from the tiles up to {@link #CAP} away and
 * from the place, so it comes out the same whichever chunk is asked for first.
 * Immutable.
 *
 * <p>What can be built on stays flat: only water has depth, and only tiles that
 * do not exist have height.
 */
public final class Relief {
	/** Tiles beyond which nothing has any influence. */
	static final int CAP = 20;
	/** Tiles kept around the chunk, for looking across its border. */
	private static final int EDGE = 2;
	/** Tiles read around it: enough for the kept ones to know everything within {@link #CAP}. */
	private static final int PAD = CAP + EDGE + 1;
	private static final int SPAN = Layout.CHUNK + 2 * PAD;
	private static final int KEPT = Layout.CHUNK + 2 * EDGE;
	/** Steps of a stored height to a block, and of a stored distance to a tile. */
	private static final float STEP = 4;
	/** Deepest water, in blocks: what is below is one plain section. */
	static final int DEEPEST = 14;
	/** No hill rises further above the plain. */
	static final int HIGHEST = 32;

	/** World tile of the first one kept. */
	private final int x0;
	private final int z0;
	private final Ground[] kinds = new Ground[KEPT * KEPT];
	/** Height over the plain, below 0 under water; null if all is flat. */
	private final byte @Nullable [] level;
	/** Of dry tiles, how far water is; null if there is none near. */
	private final byte @Nullable [] shore;
	/** Of wet tiles, a bit for each block that the shore takes, row by row. */
	private final byte @Nullable [] taken;
	private final boolean[] unknown;

	/** {@code around} are the nine chunks about this one, row by row. */
	Relief(ChunkData[] around, Ground[] table, Planet planet) {
		ChunkData here = around[4];
		int wx = here.cx * Layout.CHUNK - PAD;
		int wz = here.cz * Layout.CHUNK - PAD;
		this.x0 = wx + PAD - EDGE;
		this.z0 = wz + PAD - EDGE;
		Ground[] all = new Ground[SPAN * SPAN];
		boolean flat = true;
		boolean holes = false;

		for (int i = 0, z = 0; z < SPAN; z++) {
			for (int x = 0; x < SPAN; x++, i++) {
				ChunkData from = around[(z + Layout.CHUNK - PAD) / Layout.CHUNK * 3 + (x + Layout.CHUNK - PAD) / Layout.CHUNK];
				int id = from.tile(wx + x, wz + z);
				Ground g = id < table.length ? table[id] : null;

				if (planet == Planet.SPACE && g == null) {
					g = Ground.NONE;
				}

				all[i] = g;
				holes |= g == null;
				flat &= g != null && !g.wet();
			}
		}

		if (flat) {
			this.level = null;
			this.shore = null;
			this.taken = null;
			this.unknown = null;
			keep(all, this.kinds);
			return;
		}

		int[] nearDry = new int[SPAN * SPAN];
		int[] nearWet = new int[SPAN * SPAN];
		int[] nearShallow = new int[SPAN * SPAN];
		float[] toDry = distance(all, nearDry, g -> !g.wet());
		float[] toWet = distance(all, nearWet, Ground::wet);
		float[] toShallow = distance(all, nearShallow, g -> g.form() != Ground.Form.DEEP);
		float[] heights = new float[SPAN * SPAN];

		for (int i = 0; i < all.length; i++) {
			if (all[i] != null && all[i].wet()) {
				float depth = Math.min(1 + 0.9f * (toDry[i] - 1), 5);
				heights[i] = -Math.min(all[i].form() == Ground.Form.DEEP ? depth + 1.6f * toShallow[i] : depth, DEEPEST);
			}
		}

		if (holes) {
			boolean[] gone = new boolean[SPAN * SPAN];

			for (int i = 0, z = 0; z < SPAN; z++) {
				for (int x = 0; x < SPAN; x++, i++) {
					if (all[i] == null) {
						gone[i] = true;
						// Only what is kept needs a height, and only its reach is complete.
						if (x >= PAD - EDGE && x < SPAN - PAD + EDGE && z >= PAD - EDGE && z < SPAN - PAD + EDGE) {
							wild(all, i, wx + x, wz + z, heights, toDry[i], toWet[i], nearDry[i], nearWet[i], planet);
						}
					}
				}
			}

			this.unknown = new boolean[KEPT * KEPT];

			for (int z = 0; z < KEPT; z++) {
				System.arraycopy(gone, (z + PAD - EDGE) * SPAN + PAD - EDGE, this.unknown, z * KEPT, KEPT);
			}
		} else {
			this.unknown = null;
		}

		keep(all, this.kinds);
		this.level = new byte[KEPT * KEPT];
		this.shore = new byte[KEPT * KEPT];
		this.taken = new byte[KEPT * KEPT];

		for (int z = 0; z < KEPT; z++) {
			for (int x = 0; x < KEPT; x++) {
				int from = (z + PAD - EDGE) * SPAN + x + PAD - EDGE;
				int to = z * KEPT + x;
				this.level[to] = (byte) Math.round(heights[from] * STEP);
				this.shore[to] = (byte) (Math.min(toWet[from], CAP) * STEP);
			}
		}

		for (int z = 1; z < KEPT - 1; z++) {
			for (int x = 1; x < KEPT - 1; x++) {
				this.taken[z * KEPT + x] = take(x, z);
			}
		}
	}

	private static <T> void keep(T[] all, T[] out) {
		for (int z = 0; z < KEPT; z++) {
			System.arraycopy(all, (z + PAD - EDGE) * SPAN + PAD - EDGE, out, z * KEPT, KEPT);
		}
	}

	private interface Test {
		boolean of(Ground g);
	}

	/**
	 * For every tile, how far the nearest one that passes is and which it is. In two
	 * sweeps over straight and diagonal steps, which is within a twelfth of the truth.
	 * {@link #CAP} and more mean nothing is near.
	 */
	private static float[] distance(Ground[] all, int[] nearest, Test test) {
		float[] d = new float[all.length];
		Arrays.fill(d, CAP);

		for (int i = 0; i < all.length; i++) {
			nearest[i] = -1;

			if (all[i] != null && all[i] != Ground.NONE && test.of(all[i])) {
				d[i] = 0;
				nearest[i] = i;
			}
		}

		for (int z = 0; z < SPAN; z++) {
			for (int x = 0; x < SPAN; x++) {
				int i = z * SPAN + x;

				if (d[i] > 0) {
					step(d, nearest, i, x > 0, i - 1, 1);
					step(d, nearest, i, z > 0, i - SPAN, 1);
					step(d, nearest, i, z > 0 && x > 0, i - SPAN - 1, DIAGONAL);
					step(d, nearest, i, z > 0 && x < SPAN - 1, i - SPAN + 1, DIAGONAL);
				}
			}
		}

		for (int z = SPAN - 1; z >= 0; z--) {
			for (int x = SPAN - 1; x >= 0; x--) {
				int i = z * SPAN + x;

				if (d[i] > 0) {
					step(d, nearest, i, x < SPAN - 1, i + 1, 1);
					step(d, nearest, i, z < SPAN - 1, i + SPAN, 1);
					step(d, nearest, i, z < SPAN - 1 && x < SPAN - 1, i + SPAN + 1, DIAGONAL);
					step(d, nearest, i, z < SPAN - 1 && x > 0, i + SPAN - 1, DIAGONAL);
				}
			}
		}

		return d;
	}

	/** In 1/8, so that sums are exact in whatever order they are made. */
	private static final float DIAGONAL = 1.375f;

	private static void step(float[] d, int[] nearest, int i, boolean inside, int from, float by) {
		if (inside && d[from] + by < d[i]) {
			d[i] = d[from] + by;
			nearest[i] = nearest[from];
		}
	}

	/** Gives a tile the core knows nothing of a kind and a height, going on from what is known beside it. */
	private static void wild(Ground[] all, int i, int x, int z, float[] heights, float dry, float wet, int nearDry, int nearWet, Planet planet) {
		float far = Math.min(dry, wet) / CAP;
		far = far * far * (3 - 2 * far);
		float land = (Noise.smooth(x, z, 90, 11) * 4 + Noise.smooth(x, z, 34, 12) * 2 + Noise.smooth(x, z, 11, 13)) * 2 / 7 - 1;
		land = land * 1.8f + planet.dryness;
		float free = land >= 0 ? Math.min(land, 1) * planet.hills : Math.max(land * 22, -DEEPEST);
		// Beside a shore the ground passes from the lake's depth to the plain, by which of them is nearer.
		float dryShare = wet / (dry + wet);
		float lake = nearWet < 0 ? 0 : all[nearWet].form() == Ground.Form.DEEP ? -11 : -2.5f;
		float edge = (1 - dryShare) * lake + dryShare * 0.25f;
		float height = edge + (free - edge) * far;
		heights[i] = height;

		if (height < -0.5f) {
			Ground like = nearWet >= 0 && far < 0.6f ? all[nearWet] : null;
			all[i] = like != null ? like : height < -4 ? planet.deeps : planet.shallows;
		} else if (nearDry >= 0 && all[nearDry].natural() && Noise.patch(x, z, 5, 14) > far * 1.4f) {
			all[i] = all[nearDry];
		} else {
			all[i] = planet.wild[(int) (Noise.patch(x, z, 26, 15) * planet.wild.length)];
		}
	}

	/**
	 * Rounds off a lake: a tile of water gives up blocks at its corners, and here
	 * and there along its sides, but never more than half, so that it stays water.
	 * Against laid ground it runs straight, as along a quay.
	 */
	private byte take(int x, int z) {
		int i = z * KEPT + x;

		if (!this.kinds[i].wet() || this.unknown != null && this.unknown[i]) {
			return 0;
		}

		int n = Scale.BLOCKS_PER_TILE;
		int out = 0;
		int count = 0;
		int first = 0;
		float driest = 2;

		for (int bz = 0; bz < n; bz++) {
			for (int bx = 0; bx < n; bx++) {
				// Of the four tiles about this block, how much is water.
				float fx = (bx + 0.5f) / n - 0.5f;
				float fz = (bz + 0.5f) / n - 0.5f;
				int sx = fx < 0 ? -1 : 1;
				int sz = fz < 0 ? -1 : 1;
				float u = Math.abs(fx);
				float v = Math.abs(fz);
				float wet = (1 - u) * (1 - v) + (soft(i + sx) ? u * (1 - v) : 0) + (soft(i + sz * KEPT) ? (1 - u) * v : 0)
						+ (soft(i + sz * KEPT + sx) ? u * v : 0);

				if (wet < 0.99f && wet < 0.5f + 0.34f * Noise.smooth(Scale.block(this.x0 + x) + bx, Scale.block(this.z0 + z) + bz, 5, 21)) {
					out |= 1 << bz * n + bx;
					count++;

					if (wet < driest) {
						driest = wet;
						first = 1 << bz * n + bx;
					}
				}
			}
		}

		return (byte) (count > n * n / 2 ? first : out);
	}

	private boolean soft(int i) {
		return this.kinds[i].wet() || !this.kinds[i].natural();
	}

	// ---- by tile ----

	private int at(int tileX, int tileZ) {
		return (tileZ - this.z0) * KEPT + tileX - this.x0;
	}

	/** Whether this knows about a tile. */
	boolean keeps(int tileX, int tileZ) {
		return tileX >= this.x0 && tileX < this.x0 + KEPT && tileZ >= this.z0 && tileZ < this.z0 + KEPT;
	}

	/** Height of a tile over the plain, in blocks, below 0 under water. */
	float height(int tileX, int tileZ) {
		return this.level == null ? 0 : this.level[at(tileX, tileZ)] / STEP;
	}

	/** What a tile in or next to this chunk is made of. Never null. */
	Ground kind(int tileX, int tileZ) {
		return this.kinds[at(tileX, tileZ)];
	}

	/** Whether the core has never heard of a tile, so that nothing can stand there. */
	public boolean unknown(int tileX, int tileZ) {
		return this.unknown != null && this.unknown[at(tileX, tileZ)];
	}

	/** Tiles from a dry tile to the nearest water, or a lot. */
	float shore(int tileX, int tileZ) {
		return this.shore == null ? CAP : this.shore[at(tileX, tileZ)] / STEP;
	}

	/** Whether the shore takes a block of a tile of water. */
	boolean taken(int blockX, int blockZ) {
		int n = Scale.BLOCKS_PER_TILE;
		return this.taken != null && (this.taken[at(Scale.tile(blockX), Scale.tile(blockZ))] >> Math.floorMod(blockZ, n) * n + Math.floorMod(blockX, n) & 1) != 0;
	}

	/** A number for how the lakes lie in a square of tiles: another one if any of their columns would come out deeper or less deep. */
	int shape(int tileX, int tileZ, int size) {
		int h = 1;

		for (int z = tileZ - 1; this.level != null && z <= tileZ + size; z++) {
			for (int x = tileX - 1; x <= tileX + size; x++) {
				int i = at(x, z);
				h = (h * 31 + this.level[i]) * 31 + this.taken[i];
			}
		}

		return h;
	}

	boolean flat() {
		return this.level == null;
	}

	/** Height over the plain at the middle of a block, in blocks; below 0 it is how deep the water is. */
	float level(int blockX, int blockZ) {
		if (this.level == null) {
			return 0;
		}

		float x = (blockX + 0.5f) / Scale.BLOCKS_PER_TILE - 0.5f - this.x0;
		float z = (blockZ + 0.5f) / Scale.BLOCKS_PER_TILE - 0.5f - this.z0;
		// Never below 0: the kept tiles begin well before the chunk.
		int ix = (int) x;
		int iz = (int) z;
		int i = iz * KEPT + ix;
		float u = x - ix;
		float v = z - iz;
		float a = this.level[i] + (this.level[i + 1] - this.level[i]) * u;
		float b = this.level[i + KEPT] + (this.level[i + KEPT + 1] - this.level[i + KEPT]) * u;
		return (a + (b - a) * v) / STEP;
	}
}
