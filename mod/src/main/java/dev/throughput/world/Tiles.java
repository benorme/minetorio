package dev.throughput.world;

import dev.throughput.Throughput;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import java.util.Arrays;
import java.util.List;
import java.util.stream.Stream;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import org.jspecify.annotations.Nullable;

/** One sim chunk as read, and the single definition of which blocks it maps to ({@link Scale} says how many). Immutable. */
public final class Tiles {
	private static final BlockState AIR = Blocks.AIR.defaultBlockState();

	private final ChunkData data;
	private final Protos protos;
	private final ChunkData.Entity[] entities;
	private final short[] coverage;
	private final short[] ore;
	/** Tiles track lies on, or null for none. */
	private final boolean @Nullable [] track;
	/** Tiles under the pool of a well, or null for none. */
	private final boolean @Nullable [] pools;

	public Tiles(ChunkData data, Protos protos) {
		this(data, protos, List.of());
	}

	/** {@code over}: cliffs of the chunks beside it that may reach into this one. */
	public Tiles(ChunkData data, Protos protos, List<ChunkData.Entity> over) {
		this.data = data;
		this.protos = protos;
		this.entities = over.isEmpty() ? data.entities : Stream.concat(Arrays.stream(data.entities), over.stream()).toArray(ChunkData.Entity[]::new);
		this.coverage = cover(data, protos);
		cliffs();
		this.track = data.rails.length == 0 ? null : new boolean[Layout.CHUNK * Layout.CHUNK];

		for (ChunkData.Rail r : data.rails) {
			TrackPath.mark(this.track, r, data.cx, data.cz);
		}

		this.ore = ore(data);
		this.pools = pools(data, protos);
	}

	/**
	 * Which entity answers for each tile. Where several share one, the machine
	 * wins over things that only lie or stand about, and those over track.
	 */
	private static short[] cover(ChunkData data, Protos protos) {
		short[] grid = new short[Layout.CHUNK * Layout.CHUNK];
		int x0 = data.cx * 32;
		int z0 = data.cz * 32;

		for (int i = 0; i < data.entities.length; i++) {
			ChunkData.Entity e = data.entities[i];
			Protos.EntityProto p = protos.entity(e.proto());

			// Rolling stock is drawn where it is now, and is nowhere in particular.
			if (p == null || p.entityClass() == Layout.CLASS_STOCK) {
				continue;
			}

			for (int z = Math.max(e.minZ(p), z0); z < Math.min(e.minZ(p) + e.depth(p), z0 + 32); z++) {
				for (int x = Math.max(e.minX(p), x0); x < Math.min(e.minX(p) + e.width(p), x0 + 32); x++) {
					int at = ChunkData.index(x, z);

					if (grid[at] == 0 || rank(p) > rank(protos.entity(data.entities[grid[at] - 1].proto()))) {
						grid[at] = (short) (i + 1);
					}
				}
			}
		}

		return grid;
	}

	/** Gives cliffs what is left of the tiles they lie over; where the pieces of a rim lie over each other, to the nearest. */
	private void cliffs() {
		int x0 = Scale.block(this.data.cx * Layout.CHUNK);
		int z0 = Scale.block(this.data.cz * Layout.CHUNK);
		int side = Scale.block(Layout.CHUNK);
		double[] off = null;

		for (int i = 0; i < this.entities.length; i++) {
			ChunkData.Entity e = this.entities[i];
			Protos.EntityProto p = this.protos.entity(e.proto());
			Cliff c = p == null || p.entityClass() != Layout.CLASS_INERT ? null : Volume.of(p).cliff();

			if (c == null) {
				continue;
			}

			if (off == null) {
				off = new double[this.coverage.length];
				Arrays.fill(off, Double.MAX_VALUE);
			}

			int fx = c.first(e.x());
			int fz = c.first(e.z());

			for (int z = Scale.tile(Math.max(fz, z0)); z <= Scale.tile(Math.min(fz + c.side(), z0 + side) - 1); z++) {
				for (int x = Scale.tile(Math.max(fx, x0)); x <= Scale.tile(Math.min(fx + c.side(), x0 + side) - 1); x++) {
					int at = ChunkData.index(x, z);
					double d = Math.hypot(x + 0.5 - e.x() / (double) Layout.FX, z + 0.5 - e.z() / (double) Layout.FX);

					if (this.coverage[at] == 0 || d < off[at] && off[at] != Double.MAX_VALUE) {
						this.coverage[at] = (short) (i + 1);
						off[at] = d;
					}
				}
			}
		}
	}

	private static int rank(Protos.EntityProto p) {
		return p.entityClass() == Layout.CLASS_TRACK ? 0 : p.entityClass() == Layout.CLASS_INERT ? 1 : 2;
	}

	public ChunkData data() {
		return this.data;
	}

	public ChunkData.@Nullable Entity entity(int x, int z) {
		int i = this.coverage[ChunkData.index(x, z)];
		return i == 0 ? null : this.entities[i - 1];
	}

	/** Also the cliffs beside it that may reach into it. */
	public ChunkData.Entity[] entities() {
		return this.entities;
	}

	/** Per tile, 1 + the index into {@link #entities}, or 0. Not to be written to. */
	public short[] coverage() {
		return this.coverage;
	}

	/** Per tile, 1 + the resource on it, or 0. Not to be written to. */
	public short[] ore() {
		return this.ore;
	}

	private static short[] ore(ChunkData data) {
		short[] out = new short[Layout.CHUNK * Layout.CHUNK];

		for (ChunkData.Ore o : data.ore) {
			out[o.tile()] = (short) (o.resource() + 1);
		}

		return out;
	}

	/** A well has one tile to itself and is drawn over more. One over the edge of its chunk is not known to the next. */
	private static boolean @Nullable [] pools(ChunkData data, Protos protos) {
		boolean[] out = null;
		int last = -1;
		int reach = 0;

		for (ChunkData.Ore o : data.ore) {
			if (o.resource() != last) {
				last = o.resource();
				ModelInfo m = ModelInfo.of(protos.resources.get(last).name());
				reach = m == null ? 0 : Math.max(m.w(), m.h()) / 2;
			}

			if (reach == 0) {
				continue;
			}

			out = out == null ? new boolean[Layout.CHUNK * Layout.CHUNK] : out;
			int cx = o.tile() % Layout.CHUNK;
			int cz = o.tile() / Layout.CHUNK;

			for (int z = Math.max(0, cz - reach); z <= Math.min(Layout.CHUNK - 1, cz + reach); z++) {
				Arrays.fill(out, z * Layout.CHUNK + Math.max(0, cx - reach), z * Layout.CHUNK + Math.min(Layout.CHUNK - 1, cx + reach) + 1, true);
			}
		}

		return out;
	}

	/** Whether plants may grow at a block. */
	boolean fertile(int blockX, int blockZ) {
		return this.pools == null || !this.pools[ChunkData.index(Scale.tile(blockX), Scale.tile(blockZ))];
	}

	/** The block of ground that people have laid. */
	static BlockState laid(Protos.TileProto tile) {
		return (tile.art() != null ? Throughput.LAID : Throughput.GROUND.get(tile.ground() < Throughput.GROUND.size() ? tile.ground() : 0)).defaultBlockState();
	}

	/**
	 * What stands on the ground at a block, lowest first. Writes to {@code out}, which
	 * holds {@link Volume#LEVELS}, and returns how many there are; above is air.
	 */
	public int stack(int blockX, int blockZ, BlockState[] out) {
		int at = ChunkData.index(Scale.tile(blockX), Scale.tile(blockZ));

		if (this.coverage[at] != 0) {
			return machine(blockX, blockZ, out);
		}

		int ore = this.ore[at];

		if (ore != 0) {
			ModelInfo model = ModelInfo.of(this.protos.resources.get(ore - 1).name());
			out[0] = Throughput.ORE.defaultBlockState().setValue(PartBlock.LOOK, model == null ? Look.plain() : model.look());
			return 1;
		}

		return bend(blockX, blockZ, out);
	}

	/** Bends leave the footprint of their piece: something has to carry them there. */
	private int bend(int blockX, int blockZ, BlockState[] out) {
		if (!bent(blockX, blockZ)) {
			return 0;
		}

		out[0] = Throughput.ORE.defaultBlockState().setValue(PartBlock.LOOK, Look.plain());
		return 1;
	}

	/** Whether at a block there is nothing but track that has left the footprint of its piece. */
	boolean bent(int blockX, int blockZ) {
		int at = ChunkData.index(Scale.tile(blockX), Scale.tile(blockZ));
		return this.coverage[at] == 0 && this.track != null && this.track[at];
	}

	/** Whether the sim has built nothing in the chunk, and nothing reaches into it. */
	boolean bare() {
		return this.entities.length == 0 && this.track == null;
	}

	/** The same as {@link #stack}, but without ore: in an ordinary world that is Minecraft's own. */
	int machine(int blockX, int blockZ, BlockState[] out) {
		int i = this.coverage[ChunkData.index(Scale.tile(blockX), Scale.tile(blockZ))];

		if (i == 0) {
			return bend(blockX, blockZ, out);
		}

		ChunkData.Entity e = this.entities[i - 1];
		return stack(e, this.protos.entity(e.proto()), (x, z) -> this.coverage[ChunkData.index(x, z)] == i, blockX, blockZ, out);
	}

	/** {@code own}: asked only of tiles in the game's chunk that the block is in. */
	static int stack(ChunkData.Entity e, Protos.EntityProto p, Wild.Own own, int blockX, int blockZ, BlockState[] out) {
		Volume v = Volume.of(p);
		long column = v.column(e, p, own, blockX, blockZ);
		int n = Volume.height(column);

		for (int up = 0; up < n; up++) {
			int fill = Volume.quarters(column, up);
			out[up] = fill == 0 ? AIR : PartBlock.state(v.states, p, fill, up);
		}

		return n;
	}
}
