package dev.throughput.world;

import com.mojang.serialization.Codec;
import com.mojang.serialization.MapCodec;
import com.mojang.serialization.codecs.RecordCodecBuilder;
import dev.throughput.sim.SimHost;
import java.util.Optional;
import java.util.concurrent.CompletableFuture;
import net.minecraft.core.Holder;
import net.minecraft.core.HolderGetter;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.RegistryOps;
import net.minecraft.world.level.biome.Biome;
import net.minecraft.world.level.biome.BiomeSource;
import net.minecraft.world.level.biome.NoiseBiomeResolver;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.chunk.ChunkAccess;
import net.minecraft.world.level.chunk.ChunkGenerator;
import net.minecraft.world.level.ChunkPos;
import net.minecraft.world.level.chunk.PalettedContainerFactory;
import net.minecraft.world.level.chunk.ProtoChunk;
import net.minecraft.world.level.levelgen.RandomState;
import net.minecraft.world.level.levelgen.blending.Blender;
import org.jspecify.annotations.Nullable;

/**
 * Lays down what the sim says is there, and the natural world that follows from
 * it. With no sim running it makes empty chunks, which {@link WorldSync} fills
 * in once one is; those of a {@link FactoryLand}, where players may be waiting for
 * that, are a plain meadow till then.
 */
public final class SimChunkGenerator extends LayerGenerator implements Terrain.Biomes {
	public static final MapCodec<SimChunkGenerator> CODEC = RecordCodecBuilder.mapCodec(i -> i.group(
			Codec.intRange(0, 0xFFFE).fieldOf("surface").forGetter(g -> g.surface),
			Biome.CODEC.fieldOf("biome").forGetter(LayerGenerator::biome),
			FactoryLand.Plenty.CODEC.optionalFieldOf("land").forGetter(g -> Optional.ofNullable(g.land)),
			RegistryOps.<Biome, SimChunkGenerator>retrieveGetter(Registries.BIOME)
	).apply(i, SimChunkGenerator::new));

	static {
		// The game reads chunks as soon as it has a generator, and their notes with them.
		GroundMark.register();
	}

	private static final BlockState TURF = Blocks.GRASS_BLOCK.defaultBlockState();

	private final int surface;
	private final FactoryLand.@Nullable Plenty land;
	private final HolderGetter<Biome> biomes;
	@SuppressWarnings("unchecked")
	private final Holder<Biome>[] regions = new Holder[Region.values().length];
	private final BiomeSource far;

	public SimChunkGenerator(int surface, Holder<Biome> biome, Optional<FactoryLand.Plenty> land, HolderGetter<Biome> biomes) {
		super(biome);
		this.surface = surface;
		this.land = land.orElse(null);
		this.biomes = biomes;

		for (Region r : Region.values()) {
			this.regions[r.ordinal()] = biomes.getOrThrow(r.key);
		}

		this.far = new FarLand.Home(biome, () -> {
			SimHost host = SimHost.active();
			return host == null ? biome : of(host.rules().planet(surface).home);
		});
	}

	/** The same, but for what its land is to be like. */
	public SimChunkGenerator with(FactoryLand.Plenty land) {
		return new SimChunkGenerator(this.surface, biome(), Optional.of(land), this.biomes);
	}

	/** What a land made up from the seed is to be like; null if the ground is only what the core's file has. */
	public FactoryLand.@Nullable Plenty land() {
		return this.land;
	}

	/** The core that has the ground of this world, if there is one yet. */
	private @Nullable SimHost host() {
		return this.land == null || FactoryLand.wild(this.surface) ? SimHost.active() : null;
	}

	/** Whether this is a world without ground. */
	boolean space() {
		return biome().is(Region.SPACE.key);
	}

	@Override
	public BiomeSource getBiomeSource() {
		return FarLand.WANTED ? this.far : super.getBiomeSource();
	}

	@Override
	public int getSeaLevel() {
		return FarLand.WANTED && space() ? getMinY() : super.getSeaLevel();
	}

	@Override
	protected MapCodec<? extends ChunkGenerator> codec() {
		return CODEC;
	}

	@Override
	public Holder<Biome> of(Region region) {
		return this.regions[region.ordinal()];
	}

	/** Biomes are given out once, block by block, in {@link #createBiomes}. */
	@Override
	public CompletableFuture<ChunkAccess> createNoiseBiomes(RandomState randomState, Blender blender, ProtoChunk chunk, PalettedContainerFactory factory) {
		return CompletableFuture.completedFuture(chunk);
	}

	@Override
	public CompletableFuture<ChunkAccess> createBiomes(NoiseBiomeResolver noise, RandomState randomState, ChunkAccess chunk) {
		long start = System.nanoTime();
		SimHost host = host();
		ChunkPos pos = chunk.getPos();
		Planet planet = host == null ? Planet.GREEN : host.rules().planet(this.surface);
		Terrain.biomes(chunk, planet, host == null || planet == Planet.SPACE ? null
				: host.relief(this.surface, Scale.chunk(pos.getMinBlockX()), Scale.chunk(pos.getMinBlockZ())), this);
		NANOS.add(System.nanoTime() - start);
		return CompletableFuture.completedFuture(chunk);
	}

	@Override
	void fill(ChunkAccess chunk) {
		SimHost host = host();

		if (host != null) {
			// One of the game's chunks never straddles sim chunks.
			lay(host, this.surface, chunk);
		} else if (this.land != null) {
			lay(chunk, (x, z) -> TURF, (x, z, out) -> 0);
		}
	}

	/** Lays a whole chunk anew and notes what from. */
	static void lay(SimHost host, int surface, ChunkAccess chunk) {
		ChunkPos pos = chunk.getPos();
		int cx = Scale.chunk(pos.getMinBlockX());
		int cz = Scale.chunk(pos.getMinBlockZ());
		Terrain.Rules rules = host.rules();
		Tiles tiles = host.chunk(surface, cx, cz);
		Relief relief = host.relief(surface, cx, cz);
		new Terrain(rules.planet(surface), relief, tiles).lay(chunk);
		int shape = relief.shape(Scale.tile(pos.getMinBlockX()), Scale.tile(pos.getMinBlockZ()), GroundMark.TILES);
		chunk.setAttached(GroundMark.TYPE, GroundMark.from(rules.stamp, tiles.data(), pos, shape));
	}
}
