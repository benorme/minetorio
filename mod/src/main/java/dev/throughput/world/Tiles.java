package dev.throughput.world;

import dev.throughput.Throughput;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import org.jspecify.annotations.Nullable;

/** One sim chunk as read, and the single definition of which blocks it maps to ({@link Scale} says how many). Immutable. */
public final class Tiles {
	private static final BlockState AIR = Blocks.AIR.defaultBlockState();

	private final ChunkData data;
	private final Protos protos;
	private final short[] coverage;
	private final short[] ore;
	/** Tiles track lies on, or null for none. */
	private final boolean @Nullable [] track;

	public Tiles(ChunkData data, Protos protos) {
		this.data = data;
		this.protos = protos;
		this.coverage = cover(data, protos);
		this.track = data.rails.length == 0 ? null : new boolean[Layout.CHUNK * Layout.CHUNK];

		for (ChunkData.Rail r : data.rails) {
			new TrackPath(r).mark(this.track, data.cx, data.cz);
		}

		this.ore = ore(data);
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

	private static int rank(Protos.EntityProto p) {
		return p.entityClass() == Layout.CLASS_TRACK ? 0 : p.entityClass() == Layout.CLASS_INERT ? 1 : 2;
	}

	public ChunkData data() {
		return this.data;
	}

	public ChunkData.@Nullable Entity entity(int x, int z) {
		int i = this.coverage[ChunkData.index(x, z)];
		return i == 0 ? null : this.data.entities[i - 1];
	}

	public ChunkData.Entity[] entities() {
		return this.data.entities;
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

	/**
	 * A tile's {@code Layout.GROUND_*}. The importer does not tell lava from water
	 * or open space from soil yet, so those go by name; drop this once it does.
	 */
	public static int groundOf(Protos.TileProto tile) {
		return switch (tile.name()) {
		case "lava", "lava-hot" -> Layout.GROUND_LAVA;
		case "empty-space", "out-of-map" -> Layout.GROUND_SPACE;
		default -> tile.ground();
		};
	}

	/** The ground under a block. */
	public BlockState ground(int blockX, int blockZ) {
		int id = this.data.tile(Scale.tile(blockX), Scale.tile(blockZ));

		if (id == Layout.TILE_NONE || id >= this.protos.tiles.size()) {
			return AIR;
		}

		Protos.TileProto tile = this.protos.tiles.get(id);

		int ground = groundOf(tile);

		if (ground == Layout.GROUND_SPACE) {
			return AIR;
		}

		return Throughput.GROUND.get(ground < Throughput.GROUND.size() ? ground : 0).defaultBlockState();
	}

	/**
	 * What stands on the ground at a block, lowest first. Writes to {@code out}, which
	 * holds {@link Volume#LEVELS}, and returns how many there are; above is air.
	 */
	public int stack(int blockX, int blockZ, BlockState[] out) {
		int at = ChunkData.index(Scale.tile(blockX), Scale.tile(blockZ));
		int i = this.coverage[at];

		if (i != 0) {
			ChunkData.Entity e = this.data.entities[i - 1];
			return stack(e, this.protos.entity(e.proto()), blockX, blockZ, out);
		}

		int ore = this.ore[at];

		if (ore != 0) {
			ModelInfo model = ModelInfo.of(this.protos.resources.get(ore - 1).name());
			out[0] = Throughput.ORE.defaultBlockState().setValue(PartBlock.LOOK, model == null ? Look.plain() : model.look());
			return 1;
		}

		// Curves leave the footprint of their piece: something has to carry them there.
		if (this.track != null && this.track[at]) {
			out[0] = Throughput.ORE.defaultBlockState().setValue(PartBlock.LOOK, Look.plain());
			return 1;
		}

		return 0;
	}

	static int stack(ChunkData.Entity e, Protos.EntityProto p, int blockX, int blockZ, BlockState[] out) {
		Volume v = Volume.of(p);
		long column = v.column(e, p, blockX, blockZ);
		int n = Volume.height(column);

		for (int up = 0; up < n; up++) {
			int fill = Volume.quarters(column, up);
			out[up] = fill == 0 ? AIR : v.states[fill - 1];
		}

		return n;
	}
}
