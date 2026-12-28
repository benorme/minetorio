package dev.throughput.world;

import java.util.Set;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.LongAdder;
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
import net.minecraft.world.level.block.state.BlockState;

/** A layer of ground, what stands on it, and nothing else. */
public abstract class LayerGenerator extends ChunkGenerator {
	/** Block at a world column. */
	interface Column {
		BlockState at(int x, int z);
	}

	/** Chunks laid and the time it took, for measurements. */
	public static final LongAdder CHUNKS = new LongAdder();
	public static final LongAdder NANOS = new LongAdder();

	private final Holder<Biome> biome;

	LayerGenerator(Holder<Biome> biome) {
		super(new FixedBiomeSource(biome));
		this.biome = biome;
	}

	Holder<Biome> biome() {
		return this.biome;
	}

	/** Puts blocks into an empty chunk, if there is anything to put. */
	abstract void fill(ChunkAccess chunk);

	/** What stands on the ground at a block, as {@link Tiles#stack} gives it. */
	interface Stack {
		int at(int x, int z, BlockState[] out);
	}

	static void lay(ChunkAccess chunk, Column ground, Stack parts) {
		int x0 = chunk.getPos().getMinBlockX();
		int z0 = chunk.getPos().getMinBlockZ();
		BlockPos.MutableBlockPos pos = new BlockPos.MutableBlockPos();
		BlockState[] stack = new BlockState[Volume.LEVELS];

		for (int z = z0; z < z0 + Scale.GAME_CHUNK; z++) {
			for (int x = x0; x < x0 + Scale.GAME_CHUNK; x++) {
				chunk.setBlockState(pos.set(x, Surfaces.GROUND_Y, z), ground.at(x, z));
				int n = parts.at(x, z, stack);

				for (int up = 0; up < n; up++) {
					if (!stack[up].isAir()) {
						chunk.setBlockState(pos.set(x, Surfaces.PART_Y + up, z), stack[up]);
					}
				}
			}
		}
	}

	@Override
	public CompletableFuture<ChunkAccess> buildTerrain(ChunkAccess chunk, Blender blender, RandomState randomState,
			StructureManager structureManager, WorldGenRegion carverBiomeRegion, Set<Holder<Biome>> possibleBiomes) {
		long start = System.nanoTime();
		fill(chunk);
		NANOS.add(System.nanoTime() - start);
		CHUNKS.increment();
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
		// The game cools what lies much higher than this: with it lower, lakes would freeze.
		return Surfaces.PART_Y;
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
