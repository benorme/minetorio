package dev.throughput.world;

import com.mojang.serialization.Codec;
import com.mojang.serialization.MapCodec;
import com.mojang.serialization.codecs.RecordCodecBuilder;
import dev.throughput.sim.SimHost;
import java.util.Set;
import java.util.concurrent.CompletableFuture;
import java.util.function.BiConsumer;
import java.util.stream.Stream;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Holder;
import net.minecraft.core.HolderLookup;
import net.minecraft.server.level.WorldGenRegion;
import net.minecraft.world.level.LevelHeightAccessor;
import net.minecraft.world.level.levelgen.NoiseColumn;
import net.minecraft.world.level.StructureManager;
import net.minecraft.world.level.WorldGenLevel;
import net.minecraft.world.level.biome.Biome;
import net.minecraft.world.level.biome.FixedBiomeSource;
import net.minecraft.world.level.chunk.ChunkAccess;
import net.minecraft.world.level.chunk.ChunkGenerator;
import net.minecraft.world.level.chunk.ChunkGeneratorStructureState;
import net.minecraft.world.level.levelgen.RandomState;
import net.minecraft.world.level.levelgen.densityfunction.SamplerContext;
import net.minecraft.world.level.levelgen.blending.Blender;
import net.minecraft.world.level.levelgen.structure.StructureSet;

/**
 * Lays down what the sim says is there. With no sim running it makes empty
 * chunks, which {@link WorldSync} fills in once one is.
 */
public final class SimChunkGenerator extends ChunkGenerator {
	public static final MapCodec<SimChunkGenerator> CODEC = RecordCodecBuilder.mapCodec(i -> i.group(
			Codec.intRange(0, 0xFFFE).fieldOf("surface").forGetter(g -> g.surface),
			Biome.CODEC.fieldOf("biome").forGetter(g -> g.biome)
	).apply(i, SimChunkGenerator::new));

	private final int surface;
	private final Holder<Biome> biome;

	public SimChunkGenerator(int surface, Holder<Biome> biome) {
		super(new FixedBiomeSource(biome));
		this.surface = surface;
		this.biome = biome;
	}

	@Override
	protected MapCodec<? extends ChunkGenerator> codec() {
		return CODEC;
	}

	@Override
	public CompletableFuture<ChunkAccess> buildTerrain(ChunkAccess chunk, Blender blender, RandomState randomState,
			StructureManager structureManager, WorldGenRegion carverBiomeRegion, Set<Holder<Biome>> possibleBiomes) {
		SimHost host = SimHost.active();

		if (host != null) {
			int x0 = chunk.getPos().getMinBlockX();
			int z0 = chunk.getPos().getMinBlockZ();
			// 16 divides 32, so a Minecraft chunk never straddles sim chunks.
			Tiles tiles = new Tiles(host.chunk(this.surface, x0 >> 5, z0 >> 5), host.protos());
			BlockPos.MutableBlockPos pos = new BlockPos.MutableBlockPos();

			for (int z = z0; z < z0 + 16; z++) {
				for (int x = x0; x < x0 + 16; x++) {
					chunk.setBlockState(pos.set(x, Surfaces.GROUND_Y, z), tiles.ground(x, z));
					chunk.setBlockState(pos.set(x, Surfaces.PART_Y, z), tiles.part(x, z));
				}
			}
		}

		return CompletableFuture.completedFuture(chunk);
	}

	@Override
	public ChunkGeneratorStructureState createState(HolderLookup<StructureSet> structureSets, RandomState randomState, long seed) {
		return ChunkGeneratorStructureState.createForFlat(randomState, seed, getOrigin(randomState), this.biomeSource, Stream.empty());
	}

	@Override
	public void applyBiomeDecoration(WorldGenLevel level, ChunkAccess chunk, StructureManager structureManager) {
	}

	@Override
	public void spawnOriginalMobs(WorldGenRegion region) {
	}

	@Override
	public int getSpawnHeight(LevelHeightAccessor height) {
		return Surfaces.PART_Y;
	}

	@Override
	public int getGenDepth() {
		return 256;
	}

	@Override
	public int getSeaLevel() {
		return 0;
	}

	@Override
	public int getMinY() {
		return 0;
	}

	@Override
	public NoiseColumn getBaseColumn(int x, int z, LevelHeightAccessor height, RandomState randomState) {
		return new NoiseColumn(height.getMinY(), 0);
	}

	@Override
	public void addDebugScreenInfo(BiConsumer<String, String> addFact, RandomState randomState, BlockPos feetPos,
			SamplerContext samplerContext) {
	}
}
