package dev.throughput.world;

import com.mojang.serialization.MapCodec;
import net.minecraft.core.Holder;
import net.minecraft.world.level.biome.Biome;
import net.minecraft.world.level.chunk.ChunkAccess;
import net.minecraft.world.level.chunk.ChunkGenerator;

/** Lays down the {@link Gallery}. */
public final class GalleryGenerator extends LayerGenerator {
	public static final MapCodec<GalleryGenerator> CODEC = Biome.CODEC.fieldOf("biome").xmap(GalleryGenerator::new, LayerGenerator::biome);

	public GalleryGenerator(Holder<Biome> biome) {
		super(biome);
	}

	@Override
	protected MapCodec<? extends ChunkGenerator> codec() {
		return CODEC;
	}

	@Override
	void fill(ChunkAccess chunk) {
		Gallery gallery = Gallery.get();
		lay(chunk, gallery::ground, gallery::stack);
	}
}
