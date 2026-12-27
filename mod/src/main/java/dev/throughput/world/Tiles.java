package dev.throughput.world;

import dev.throughput.Throughput;
import dev.throughput.nat.ChunkData;
import dev.throughput.nat.Layout;
import dev.throughput.nat.Protos;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;

/** The single definition of which blocks a sim chunk maps to. */
public final class Tiles {
	/** Ground codes of the C ABI, and one of ours: slabs laid by hand. */
	static final int PAVED = 4;
	static final int PATH = 6;
	private static final BlockState AIR = Blocks.AIR.defaultBlockState();

	private final ChunkData data;
	private final Protos protos;
	private final short[] coverage;

	public Tiles(ChunkData data, Protos protos) {
		this.data = data;
		this.protos = protos;
		this.coverage = data.coverage(protos);
	}

	public BlockState ground(int x, int z) {
		int id = this.data.tile(x, z);

		if (id == Layout.TILE_NONE || id >= this.protos.tiles.size()) {
			return AIR;
		}

		Protos.TileProto tile = this.protos.tiles.get(id);
		// The core has one paved class; the art tells poured from laid.
		int ground = tile.ground() == PAVED && tile.name().contains("path") ? PATH : tile.ground();
		return Throughput.GROUND.get(ground < Throughput.GROUND.size() ? ground : 0).defaultBlockState();
	}

	public BlockState part(int x, int z) {
		int i = this.coverage[ChunkData.index(x, z)];

		if (i == 0) {
			return AIR;
		}

		return part(this.protos.entity(this.data.entities[i - 1].proto()));
	}

	static BlockState part(Protos.EntityProto p) {
		ModelInfo model = ModelInfo.of(p.name());
		return Throughput.PART.defaultBlockState().setValue(PartBlock.LOW, p.is(Layout.PF_BELT))
				.setValue(PartBlock.LOOK, model == null ? Look.STEEL : model.look());
	}
}
