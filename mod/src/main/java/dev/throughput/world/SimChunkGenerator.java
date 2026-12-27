package dev.throughput.world;

import com.mojang.serialization.Codec;
import com.mojang.serialization.MapCodec;
import com.mojang.serialization.codecs.RecordCodecBuilder;
import dev.throughput.sim.SimHost;
import net.minecraft.core.Holder;
import net.minecraft.world.level.biome.Biome;
import net.minecraft.world.level.chunk.ChunkAccess;
import net.minecraft.world.level.chunk.ChunkGenerator;
import net.minecraft.world.level.ChunkPos;

/**
 * Lays down what the sim says is there. With no sim running it makes empty
 * chunks, which {@link WorldSync} fills in once one is.
 */
public final class SimChunkGenerator extends LayerGenerator {
	public static final MapCodec<SimChunkGenerator> CODEC = RecordCodecBuilder.mapCodec(i -> i.group(
			Codec.intRange(0, 0xFFFE).fieldOf("surface").forGetter(g -> g.surface),
			Biome.CODEC.fieldOf("biome").forGetter(LayerGenerator::biome)
	).apply(i, SimChunkGenerator::new));

	private final int surface;

	public SimChunkGenerator(int surface, Holder<Biome> biome) {
		super(biome);
		this.surface = surface;
	}

	@Override
	protected MapCodec<? extends ChunkGenerator> codec() {
		return CODEC;
	}

	@Override
	void fill(ChunkAccess chunk) {
		SimHost host = SimHost.active();

		if (host != null) {
			// 16 divides 32, so a Minecraft chunk never straddles sim chunks.
			ChunkPos pos = chunk.getPos();
			Tiles tiles = new Tiles(host.chunk(this.surface, pos.getMinBlockX() >> 5, pos.getMinBlockZ() >> 5), host.protos());
			lay(chunk, tiles::ground, tiles::part);
		}
	}
}
