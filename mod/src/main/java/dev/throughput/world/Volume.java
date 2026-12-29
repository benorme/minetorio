package dev.throughput.world;

import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.Executor;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicIntegerArray;
import java.util.concurrent.atomic.AtomicReferenceArray;
import net.minecraft.util.Util;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.phys.shapes.VoxelShape;
import org.joml.Matrix4f;
import org.joml.Vector3f;
import org.jspecify.annotations.Nullable;

/**
 * Which blocks above its footprint a machine fills, so that it is as solid and
 * as easy to point at as it looks. Taken from the boxes of its model; parts that
 * swing out, such as arms, do not count.
 */
public final class Volume {
	/** Blocks above the ground that parts may stand in: ten tiles' worth. */
	public static final int LEVELS = 10 * Scale.BLOCKS_PER_TILE;
	/** Of a column, for each level: enough for 0 to 4 quarters, and for all levels in a long. */
	private static final int BITS = 3;
	private static final int MASK = (1 << BITS) - 1;
	/** Model units to a block, and to a quarter of one. */
	private static final int CELL = ModelBox.UNITS / Scale.BLOCKS_PER_TILE;
	private static final int QUARTER = CELL / 4;
	private static final Map<Protos.EntityProto, Volume> CACHE = new ConcurrentHashMap<>();

	/** Works out what stops one, a kind of machine after the other: some take a third of a second, which nobody shall wait for. */
	private static final Executor HULLS = Executors.newSingleThreadExecutor(r -> {
		Thread t = new Thread(r, "Throughput hulls");
		t.setDaemon(true);
		t.setPriority(Thread.MIN_PRIORITY);
		return t;
	});

	/** The footprint facing north, in blocks. */
	private final int w;
	private final int h;
	/** Per block of it, row by row: how many quarters of each level are filled, lowest first. */
	private final long[] fill;
	/** Of a rock or a tree, which fills other blocks wherever it stands: its looks. Null for all else. */
	private ModelInfo.Rock @Nullable [] rock;
	private @Nullable Cliff cliff;
	/** Of all else in the wild whose blocks the art gives. */
	private @Nullable Solid solid;
	/** How any of these is turned and sized. */
	private Wild wild = Wild.AS_IT_IS;
	/** What of it stops one, by its looks if some of them have other parts, made aside once one is placed or walked up to; null if quarters of a block have to do. */
	private @Nullable AtomicReferenceArray<Hull> hulls;
	/** 1 for each of them that is made or about to be. */
	private @Nullable AtomicIntegerArray asked;
	private List<ModelBox> boxes = List.of();
	private int[] looks = {};
	/** The block to stand there, by quarters less one. */
	BlockState[] states;

	/** A footprint in tiles. */
	Volume(int w, int h) {
		this.w = Scale.block(w);
		this.h = Scale.block(h);
		this.fill = new long[this.w * this.h];
	}

	/** Quarters filled at a level of a column. */
	public static int quarters(long column, int level) {
		return (int) (column >>> level * BITS) & MASK;
	}

	/** Blocks from the ground to the top of a column. */
	public static int height(long column) {
		return (Long.SIZE - Long.numberOfLeadingZeros(column) + BITS - 1) / BITS;
	}

	/** The same to a quarter of a block. */
	static double top(long column) {
		int n = height(column);
		return n == 0 ? 0 : n - 1 + quarters(column, n - 1) / 4.0;
	}

	/** How high each block of the footprint stands, in blocks, row by row, facing north. */
	float[] heights() {
		float[] out = new float[this.fill.length];

		for (int i = 0; i < out.length; i++) {
			out[i] = (float) top(this.fill[i]);
		}

		return out;
	}

	/** How high the highest column stands, in blocks. */
	public double top() {
		double top = 0;

		for (long column : this.fill) {
			top = Math.max(top, top(column));
		}

		return top;
	}

	/** The same for one of them. */
	public double top(ChunkData.Entity e) {
		if (this.solid != null) {
			return this.solid.top(this.wild.look(e.x(), e.z(), e.shape()));
		}

		return this.cliff != null ? this.cliff.top(e) : this.rock == null ? top() : rockHeight(e) / 4.0;
	}

	/** Null for all that is none. */
	public @Nullable Cliff cliff() {
		return this.cliff;
	}

	/** Filled from a level up to a height above the ground. */
	static long pile(int from, int quarters) {
		long column = 0;

		for (int y = from, left = quarters - 4 * from; left > 0 && y < LEVELS; y++, left -= 4) {
			column |= (long) Math.min(left, 4) << y * BITS;
		}

		return column;
	}

	/** Whether it is a rock or a tree, of which no two are the same. */
	public boolean natural() {
		return this.rock != null;
	}

	/** Height of a rock in quarters of a block. */
	private int rockHeight(ChunkData.Entity e) {
		return Math.max(1, Math.round(rock(e).height() * this.wild.scale(e.x(), e.z()) / 4));
	}

	/** All looks of a tree have one trunk. */
	private ModelInfo.Rock rock(ChunkData.Entity e) {
		return this.rock[this.rock.length == 1 ? 0 : this.wild.look(e.x(), e.z(), e.shape())];
	}

	/**
	 * What a rock fills over a block of its footprint, turned and sized as it is drawn: as high as
	 * it stands there, the higher spots counting for more, if it covers a third of the block. A
	 * player's eyes are that far from what they walk into, so they do not look at a rock from
	 * inside. The block with its middle always counts, and for half its height at least. A trunk
	 * fills one block or two, then, and not all four of its tile.
	 */
	private long rock(ChunkData.Entity e, int minX, int minZ, int cx, int cz) {
		Wild wild = this.wild;
		ModelInfo.Rock rock = rock(e);
		float size = wild.scale(e.x(), e.z());
		double turn = 2 * Math.PI * wild.turn(e.x(), e.z()) / wild.turns();
		float sin = (float) Math.sin(turn) / size;
		float cos = (float) Math.cos(turn) / size;
		float dx = cx - this.w / 2f - wild.stray(e.x(), e.z(), minX, this.w / Scale.BLOCKS_PER_TILE, true) * Scale.BLOCKS_PER_TILE;
		float dz = cz - this.h / 2f - wild.stray(e.x(), e.z(), minZ, this.h / Scale.BLOCKS_PER_TILE, false) * Scale.BLOCKS_PER_TILE;
		int covered = 0;
		int sum = 0;
		int squares = 0;

		for (int i = 0; i < 16; i++) {
			float x = dx + (i & 3) / 4f + 0.125f;
			float z = dz + (i >> 2) / 4f + 0.125f;
			int up = rock.at(x * cos + z * sin, z * cos - x * sin);
			covered += up > 0 ? 1 : 0;
			sum += up;
			squares += up * up;
		}

		boolean middle = dx <= 0 && dx > -1 && dz <= 0 && dz > -1;

		if (covered < 5 && !middle) {
			return 1;
		}

		float up = Math.max(sum == 0 ? 0 : (float) squares / sum, middle ? rock.height() / 2f : 0);
		return pile(0, Math.max(1, Math.round(up * size / 4)));
	}

	public static Volume of(Protos.EntityProto p) {
		return CACHE.computeIfAbsent(p, Volume::make);
	}

	private static Volume make(Protos.EntityProto p) {
		Volume v = filled(p);
		ModelInfo m = ModelInfo.of(p.name());
		Look look = m == null ? Look.plain() : m.look();
		v.states = PartBlock.swims(p) ? PartBlock.bodiless(look) : PartBlock.states(look);

		if (v.hulls != null) {
			// Before anybody walks into the first of its kind: a large one takes a while.
			Util.backgroundExecutor().execute(() -> v.hull(0));
		}

		return v;
	}

	/** Without the blocks to stand there. */
	static Volume filled(Protos.EntityProto p) {
		Volume v = new Volume(p.w(), p.h());
		ModelInfo m = ModelInfo.of(p.name());
		v.cliff = m == null ? null : m.cliff();

		if (m != null && v.cliff == null && m.wild() != null) {
			ModelInfo.Rock trunk = m.rocks() == null && m.solid() == null ? ModelInfo.trunk(m.boxes(), m.w(), m.h()) : null;
			v.wild = m.wild();
			v.solid = m.solid();
			v.rock = trunk == null ? m.rocks() : new ModelInfo.Rock[] {trunk};
		}

		boolean flat = p.is(Layout.PF_BELT) && p.variant() == Layout.BELT_PLAIN || m == null && (p.entityClass() == Layout.CLASS_TRACK || p.name().contains("rail"));

		if (m != null && !flat) {
			List<ModelBox> fitted = new ArrayList<>();

			for (ModelBox b : m.boxes()) {
				// As the client fits models: about the centre, on the ground.
				ModelBox fit = b.fitted(m.scale(), (p.w() - m.w() * m.scale()) * ModelBox.UNITS / 2, (p.h() - m.h() * m.scale()) * ModelBox.UNITS / 2);
				v.add(fit);
				fitted.add(fit);
			}

			if (m.wild() == null && v.cliff == null && !PartBlock.overridden(p)) {
				v.boxes = fitted;
				v.looks = m.looks();
				v.hulls = new AtomicReferenceArray<>(m.shapeKey().equals("pipe") ? 16 : 1);
				v.asked = new AtomicIntegerArray(v.hulls.length());
			}
		}

		for (int i = 0; i < v.fill.length; i++) {
			for (int y = 0; m == null && !flat && y < Math.min(LEVELS, Scale.block(p.height())); y++) {
				v.fill[i] |= 4L << y * BITS;
			}

			// Every block of the footprint answers to the machine, even where it is
			// open. Belts and track are a quarter of a tile high.
			if (quarters(v.fill[i], 0) == 0) {
				v.fill[i] |= flat ? Scale.BLOCKS_PER_TILE : 1;
			}
		}

		return v;
	}

	/** A turned box counts slice by slice, so that a brace does not fill the whole block around it. */
	void add(ModelBox b) {
		float[] all = b.bounds();

		if (b.turn() == null) {
			add(all[0], all[1], all[2], all[3], all[4], all[5]);
			return;
		}

		Matrix4f back = new Matrix4f(b.turn()).invert();
		Vector3f p = new Vector3f();

		for (int y = Math.max(0, (int) Math.floor(all[1] / QUARTER)); y * QUARTER < all[4]; y++) {
			for (int bz = Math.max(0, (int) Math.floor(all[2] / CELL)); bz < this.h && bz * CELL < all[5]; bz++) {
				for (int bx = Math.max(0, (int) Math.floor(all[0] / CELL)); bx < this.w && bx * CELL < all[3]; bx++) {
					float[] in = {Float.MAX_VALUE, Float.MAX_VALUE, -Float.MAX_VALUE, -Float.MAX_VALUE};

					for (int i = 0; i < QUARTER * CELL * CELL; i++) {
						int x = bx * CELL + i % CELL;
						int z = bz * CELL + i / CELL % CELL;

						if (b.holds(back.transformPosition(x + 0.5f, y * QUARTER + i / (CELL * CELL) + 0.5f, z + 0.5f, p), 0.5f)) {
							in[0] = Math.min(in[0], x);
							in[1] = Math.min(in[1], z);
							in[2] = Math.max(in[2], x + 1);
							in[3] = Math.max(in[3], z + 1);
						}
					}

					if (in[0] < in[2]) {
						add(in[0], y * QUARTER, in[1], in[2], y * QUARTER + QUARTER, in[3]);
					}
				}
			}
		}
	}

	private void add(float x0, float y0, float z0, float x1, float y1, float z1) {
		// A box that only grazes a block does not fill it.
		float least = CELL * 3 / 16f;

		for (int z = Math.max(0, (int) Math.floor(z0 / CELL)); z < this.h && z * CELL < z1; z++) {
			for (int x = Math.max(0, (int) Math.floor(x0 / CELL)); x < this.w && x * CELL < x1; x++) {
				if (Math.min(x1, x * CELL + CELL) - Math.max(x0, x * CELL) < least && Math.min(z1, z * CELL + CELL) - Math.max(z0, z * CELL) < least) {
					continue;
				}

				for (int y = Math.max(0, (int) Math.floor(y0 / CELL)); y < LEVELS && y * CELL < y1; y++) {
					int quarters = Math.clamp((int) Math.ceil((y1 - y * CELL) / QUARTER), 1, 4);
					int at = z * this.w + x;
					int old = quarters(this.fill[at], y);

					if (quarters > old) {
						this.fill[at] += (long) (quarters - old) << y * BITS;
					}
				}
			}
		}
	}

	/** The same without waiting for it: null until it is there, which is soon after the first time of asking. */
	@Nullable Hull ready(int look) {
		if (this.hulls == null) {
			return null;
		}

		int i = look & this.hulls.length() - 1;
		Hull found = this.hulls.get(i);

		if (found == null && this.asked.get(i) == 0 && this.asked.compareAndSet(i, 0, 1)) {
			HULLS.execute(() -> hull(i));
		}

		return found;
	}

	/** What of it stops one in one of its looks, or null. Can take long. */
	@Nullable Hull hull(int look) {
		AtomicReferenceArray<Hull> all = this.hulls;

		if (all == null) {
			return null;
		}

		int i = look & all.length() - 1;
		Hull found = all.get(i);

		if (found == null) {
			found = new Hull(grid(i).closed());
			all.set(i, found);
		}

		return found;
	}

	/** Its drawn body in one of its looks, for a hull to be made of. */
	Hull.Grid grid(int look) {
		List<ModelBox> there = new ArrayList<>();

		for (int k = 0; k < this.boxes.size(); k++) {
			if (this.hulls.length() == 1 || (this.looks[k] >> look & 1) != 0) {
				there.add(this.boxes.get(k));
			}
		}

		return new Hull.Grid(this.w, this.h, there, (x, up, z) -> quarters(at(x, z), up) > 0);
	}

	/** What of it stops one in a block of the world that {@code e} lies under, so many above the ground; null if all of the block does, or as long as nobody knows. */
	@Nullable VoxelShape stops(ChunkData.Entity e, Protos.EntityProto p, int x, int up, int z) {
		Hull hull = ready(e.shape());
		return hull == null ? null : hull.at((e.dir() & 3) == 0 ? e.turns() : 0, x - Scale.block(e.minX(p)), up, z - Scale.block(e.minZ(p)));
	}

	/** The column over one block of the footprint facing north. */
	long at(int x, int z) {
		return this.fill[z * this.w + x];
	}

	/** The same with a block on the ground in any case where the client draws it from. */
	long column(ChunkData.Entity e, Protos.EntityProto p, Wild.Own own, int x, int z) {
		long column = column(e, p, x, z);
		int tx = Scale.tile(x);
		int tz = Scale.tile(z);
		boolean draws = this.solid != null && quarters(column, 0) == 0 && Scale.block(tx) == x && Scale.block(tz) == z
				&& Wild.first(own, e.minX(p), e.minZ(p), e.width(p), e.depth(p), Scale.gameChunk(tx) * Wild.CHUNK, Scale.gameChunk(tz) * Wild.CHUNK, tx, tz);
		return draws ? column | 1 : column;
	}

	/** The column over a block of the world that {@code e} lies under. */
	public long column(ChunkData.Entity e, Protos.EntityProto p, int x, int z) {
		ready(e.shape());
		int cx = x - Scale.block(e.minX(p));
		int cz = z - Scale.block(e.minZ(p));

		if (this.cliff != null) {
			boolean own = cx >= 0 && cz >= 0 && cx < this.w && cz < this.h;
			long column = this.cliff.column(e, x, z);
			return column == 0 && own ? 1 : column;
		}

		if (this.solid != null) {
			// Those that are not square stand by halves of a turn.
			return this.solid.at(this.wild.look(e.x(), e.z(), e.shape()), this.wild.turn(e.x(), e.z()) * 4 / this.wild.turns(), cx, cz);
		}

		if (this.rock != null) {
			return rock(e, e.minX(p), e.minZ(p), cx, cz);
		}

		// Between the main directions the footprint is that of north.
		if ((e.dir() & 3) == 0) {
			int mx = cx;
			int mz = cz;

			switch (e.turns()) {
			case 1 -> {
				mx = cz;
				mz = this.h - 1 - cx;
			}
			case 2 -> {
				mx = this.w - 1 - cx;
				mz = this.h - 1 - cz;
			}
			case 3 -> {
				mx = this.w - 1 - cz;
				mz = cx;
			}
			default -> {
			}
			}

			cx = mx;
			cz = mz;
		}

		return cx < 0 || cz < 0 || cx >= this.w || cz >= this.h ? 1 : this.fill[cz * this.w + cx];
	}
}
