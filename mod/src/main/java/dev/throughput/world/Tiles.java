package dev.throughput.world;

import dev.throughput.Throughput;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import org.jspecify.annotations.Nullable;

/** One sim chunk as read, and the single definition of which blocks it maps to. Immutable. */
public final class Tiles {
	private static final BlockState AIR = Blocks.AIR.defaultBlockState();

	private final ChunkData data;
	private final Protos protos;
	private final short[] coverage;
	private final short[] ore;

	public Tiles(ChunkData data, Protos protos) {
		this.data = data;
		this.protos = protos;
		this.coverage = data.coverage(protos);
		this.ore = ore(data);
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

	public BlockState ground(int x, int z) {
		int id = this.data.tile(x, z);

		if (id == Layout.TILE_NONE || id >= this.protos.tiles.size()) {
			return AIR;
		}

		Protos.TileProto tile = this.protos.tiles.get(id);

		// The core has no class for "nothing there", which is what surrounds a platform.
		if (tile.name().equals("empty-space") || tile.name().equals("out-of-map")) {
			return AIR;
		}

		int ground = tile.ground();
		return Throughput.GROUND.get(ground < Throughput.GROUND.size() ? ground : 0).defaultBlockState();
	}

	/** What stands in a tile {@code level} blocks above the ground, or null from there on up. */
	public @Nullable BlockState part(int x, int level, int z) {
		int i = this.coverage[ChunkData.index(x, z)];

		if (i == 0) {
			int ore = level > 0 ? 0 : this.ore[ChunkData.index(x, z)];
			return ore == 0 ? null : ore(this.protos.resources.get(ore - 1).name());
		}

		ChunkData.Entity e = this.data.entities[i - 1];
		return part(e, this.protos.entity(e.proto()), x, level, z);
	}

	private static BlockState ore(String name) {
		ModelInfo model = ModelInfo.of(name);
		return Throughput.ORE.defaultBlockState().setValue(PartBlock.LOOK, model == null ? Look.plain() : model.look());
	}

	/** Null once nothing more stands above. */
	static @Nullable BlockState part(ChunkData.Entity e, Protos.EntityProto p, int x, int level, int z) {
		long column = Volume.of(p).column(e, p, x, z) >>> level * 4;

		if (column == 0) {
			return null;
		}

		int fill = (int) (column & 15);

		if (fill == 0) {
			return AIR;
		}

		ModelInfo model = ModelInfo.of(p.name());
		return Throughput.PART.defaultBlockState().setValue(PartBlock.FILL, fill).setValue(PartBlock.LOOK, model == null ? Look.plain() : model.look());
	}
}
