package dev.throughput.world;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import dev.throughput.nat.Land;
import dev.throughput.nat.Layout;
import dev.throughput.nat.NativeWorld;
import java.awt.image.BufferedImage;
import java.io.File;
import java.io.IOException;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Random;
import java.util.Set;
import java.util.TreeSet;
import java.util.stream.Collectors;
import javax.imageio.ImageIO;
import net.minecraft.SharedConstants;
import net.minecraft.core.QuartPos;
import net.minecraft.core.RegistryAccess;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.RegistryDataLoader;
import net.minecraft.server.Bootstrap;
import net.minecraft.server.packs.PackType;
import net.minecraft.server.packs.repository.ServerPacksSource;
import net.minecraft.server.packs.resources.MultiPackResourceManager;
import net.minecraft.server.packs.resources.ResourceManager;
import net.minecraft.tags.BiomeTags;
import net.minecraft.tags.TagLoader;
import net.minecraft.world.level.LevelHeightAccessor;
import net.minecraft.world.level.biome.NoiseBiomeResolver;
import net.minecraft.world.level.chunk.ChunkGenerator;
import net.minecraft.world.level.chunk.ChunkGeneratorStructureState;
import net.minecraft.world.level.dimension.LevelStem;
import net.minecraft.world.level.levelgen.RandomState;
import net.minecraft.world.level.levelgen.densityfunction.SamplerContext;
import net.minecraft.world.level.levelgen.presets.WorldPresets;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/** Where fields of ore come to lie in the land that Minecraft makes. */
class SitesTest {
	static {
		SharedConstants.tryDetectVersion();
		Bootstrap.bootStrap();
	}

	private static final RegistryAccess.Frozen VANILLA = load();
	static final ChunkGenerator LAND = VANILLA.lookupOrThrow(Registries.WORLD_PRESET).getOrThrow(WorldPresets.NORMAL).value().createWorldDimensions()
			.get(LevelStem.OVERWORLD).orElseThrow().generator();
	static final LevelHeightAccessor HEIGHT = LevelHeightAccessor.create(-64, 384);

	@TempDir
	static Path dir;

	@BeforeAll
	static void core() throws IOException {
		NativeWorld.loadLibrary(dir.resolve("cache"));
	}

	/** All that Minecraft says of its worlds, with the tags, as when a world is opened. */
	private static RegistryAccess.Frozen load() {
		ResourceManager pack = new MultiPackResourceManager(PackType.SERVER_DATA, List.of(ServerPacksSource.createVanillaPackSource().fullResources()));
		RegistryAccess.Frozen fixed = RegistryAccess.fromRegistryOfRegistries(BuiltInRegistries.REGISTRY);
		return RegistryDataLoader.load(pack, TagLoader.buildUpdatedLookups(fixed, TagLoader.loadTagsForExistingRegistries(pack, fixed)), RegistryDataLoader.WORLD_REGISTRIES, Runnable::run)
				.join();
	}

	static ChunkGeneratorStructureState state(long seed) {
		RandomState random = RandomState.createForGenerator(VANILLA.lookupOrThrow(Registries.NOISE), seed, LAND, HEIGHT);
		return LAND.createState(VANILLA.lookupOrThrow(Registries.STRUCTURE_SET), random, seed);
	}

	private static Sites sites(long seed) {
		return new Sites(LAND, state(seed), HEIGHT, Layout.LAND_NEWEST);
	}

	@Test
	void everyWorldBeginsWithFourFields() {
		for (long seed = 1; seed <= 12; seed++) {
			ChunkGeneratorStructureState state = state(seed);
			List<Sites.Site> start = new Sites(LAND, state, HEIGHT, Layout.LAND_NEWEST).start();
			assertEquals(Set.of(Land.Ore.IRON, Land.Ore.COPPER, Land.Ore.COAL, Land.Ore.STONE), start.stream().map(s -> s.patch().ore()).collect(Collectors.toSet()), "seed " + seed);

			for (Sites.Site s : start) {
				double far = Math.hypot(Scale.block(s.x()) - state.getDimensionOrigin().getMiddleBlockX(), Scale.block(s.z()) - state.getDimensionOrigin().getMiddleBlockZ());
				System.out.printf("seed %d: %s %.0f blocks off, moved by %.0f, at %d%n", seed, s.patch().ore(), far,
						Math.abs(far - 2 * Math.hypot(s.patch().x(), s.patch().z())), s.y());
				assertTrue(far < 500, "seed " + seed + ": " + s);
				assertTrue(s.y() >= LAND.getSeaLevel(), "seed " + seed + ": " + s);
			}
		}
	}

	@Test
	void itDoesNotMatterWhatIsSeenFirst() {
		List<Integer> chunks = new ArrayList<>();

		for (int i = 0; i < 4096; i++) {
			chunks.add(i);
		}

		List<Set<String>> found = new ArrayList<>();

		for (int turn = 0; turn < 2; turn++) {
			Sites sites = sites(5);
			Set<String> all = new TreeSet<>();

			for (int i : chunks) {
				int x = (i % 64 - 32) * 16;
				int z = (i / 64 - 32) * 16;
				sites.within(x, z, x + 15, z + 15).forEach(s -> all.add(s.toString()));
			}

			found.add(all);
			Collections.shuffle(chunks, new Random(3));
		}

		assertEquals(found.get(0), found.get(1));
		assertTrue(found.get(0).size() > 4, found.toString());
	}

	/** Much of the land will not do for a field, so it is looked for one round about; a player who walks is to come by as many as in a flat world. */
	@Test
	void thereAreAsManyOnLandAsTheGeneratorMeans() {
		double there = 0;
		double meant = 0;

		for (long seed = 1; seed <= 6; seed++) {
			ChunkGeneratorStructureState state = state(seed);
			Sites sites = new Sites(LAND, state, HEIGHT, Layout.LAND_NEWEST);
			NoiseBiomeResolver biomes = LAND.getBiomeSource().createResolver(state.randomState().createClimateSampler(SamplerContext.EMPTY_UNCACHED));
			int half = 2000;
			int mx = state.getDimensionOrigin().getMiddleBlockX();
			int mz = state.getDimensionOrigin().getMiddleBlockZ();
			int land = 0;
			int all = 0;

			for (int z = mz - half; z < mz + half; z += 16) {
				for (int x = mx - half; x < mx + half; x += 16) {
					var b = biomes.getNoiseBiome(QuartPos.fromBlock(x), QuartPos.fromBlock(127), QuartPos.fromBlock(z));
					land += b.is(BiomeTags.IS_OCEAN) || b.is(BiomeTags.IS_RIVER) ? 0 : 1;
					all++;
				}
			}

			long start = System.nanoTime();
			List<Sites.Site> fields = sites.within(mx - half, mz - half, mx + half - 1, mz + half - 1);
			long took = System.nanoTime() - start;
			fields.removeIf(s -> Math.abs(Scale.block(s.x()) - mx) > half || Math.abs(Scale.block(s.z()) - mz) > half);
			int half2 = half / Scale.BLOCKS_PER_TILE;
			long patches = sites.land.patches(-half2, -half2, half2, half2).stream().filter(p -> Math.abs(p.x()) < half2 && Math.abs(p.z()) < half2).count();
			System.out.printf("MAP seed %d: %.1f km² of land, %d fields, %.1f to a km²; the generator means %.1f; %.0f ms%n", seed, 16.0 * land / all, fields.size(),
					fields.size() / (16.0 * land / all), patches / 16.0, took / 1e6);
			there += fields.size();
			meant += (double) patches * land / all;

			for (Sites.Site a : fields) {
				double far = Math.hypot(Scale.block(a.x()) - mx, Scale.block(a.z()) - mz);
				assertTrue(a.patch().ore() != Land.Ore.URANIUM || far > 780, a + " is at " + far);
				assertTrue(a.patch().ore() != Land.Ore.OIL || far > 580, a + " is at " + far);
				assertTrue(fields.stream().noneMatch(b -> b != a && b.meets(a, 0)), "seed " + seed + ": " + a + " touches another");
			}
		}

		System.out.printf("MAP %.0f %% of what is meant%n", 100 * there / meant);
		assertTrue(there > 0.8 * meant, there + " of " + meant);
	}

	@Test
	void aMapIsToldTheFieldsOfAnArea() {
		ChunkGeneratorStructureState state = state(3);
		Sites sites = new Sites(LAND, state, HEIGHT, Layout.LAND_NEWEST);
		int mx = state.getDimensionOrigin().getMiddleBlockX();
		int mz = state.getDimensionOrigin().getMiddleBlockZ();
		List<Sites.Field> all = sites.fields(mx - 1500, mz - 1500, mx + 1500, mz + 1500);

		for (Sites.Site s : sites.start()) {
			int[] tiles = new int[121 * 121];
			sites.land.patch(s.patch(), s.patch().x() - 60, s.patch().z() - 60, s.patch().x() + 61, s.patch().z() + 61, tiles);
			long holds = Arrays.stream(tiles).asLongStream().sum();
			assertTrue(holds > 10_000, s + " holds " + holds);
			assertTrue(all.contains(new Sites.Field(s.patch().ore(), Scale.block(s.x()), s.y(), Scale.block(s.z()), Scale.block(s.patch().reach()), holds)), s.toString());
			// Asked for from its edge, and not from beside it.
			int r = Scale.block(s.patch().reach());
			int x = Scale.block(s.x()) + r;
			int z = Scale.block(s.z());
			assertTrue(sites.fields(x, z, x + 15, z).stream().anyMatch(f -> f.amount() == holds));
			assertTrue(sites.fields(x + 1, z, x + 16, z).stream().noneMatch(f -> f.amount() == holds));
		}

		assertTrue(all.stream().filter(f -> f.ore() == Land.Ore.OIL).allMatch(f -> f.amount() >= 100), "wells of " + all);
		long start = System.nanoTime();
		assertEquals(all, sites.fields(mx - 1500, mz - 1500, mx + 1500, mz + 1500));
		System.out.printf("MAP %d fields of 9 km² asked for again: %.2f ms%n", all.size(), (System.nanoTime() - start) / 1e6);
	}

	@Test
	void aDirectionIsTheNearestOfEight() {
		assertEquals(List.of("north", "east", "south", "west"), List.of(Sites.way(0, -9), Sites.way(9, 1), Sites.way(2, 9), Sites.way(-9, 0)));
		assertEquals(List.of("north-east", "south-east", "south-west", "north-west"), List.of(Sites.way(9, -7), Sites.way(9, 9), Sites.way(-7, 9), Sites.way(-9, -9)));
	}

	/** A map of the land with its fields, for whoever wants to look: THROUGHPUT_MAP names the file. */
	@Test
	void map() throws IOException {
		String to = System.getenv("THROUGHPUT_MAP");

		if (to == null) {
			return;
		}

		long seed = Long.parseLong(System.getenv().getOrDefault("THROUGHPUT_SEED", "5"));
		int half = 2000;
		int step = 4;
		ChunkGeneratorStructureState state = state(seed);
		int mx = state.getDimensionOrigin().getMiddleBlockX();
		int mz = state.getDimensionOrigin().getMiddleBlockZ();
		Sites sites = new Sites(LAND, state, HEIGHT, Layout.LAND_NEWEST);
		NoiseBiomeResolver biomes = LAND.getBiomeSource().createResolver(state.randomState().createClimateSampler(SamplerContext.EMPTY_UNCACHED));
		BufferedImage image = new BufferedImage(2 * half / step, 2 * half / step, BufferedImage.TYPE_INT_RGB);

		for (int i = 0; i < image.getWidth() * image.getHeight(); i++) {
			var b = biomes.getNoiseBiome(QuartPos.fromBlock(mx - half + i % image.getWidth() * step), QuartPos.fromBlock(127), QuartPos.fromBlock(mz - half + i / image.getWidth() * step));
			image.setRGB(i % image.getWidth(), i / image.getWidth(), b.is(BiomeTags.IS_OCEAN) ? 0x3A5F8A : b.is(BiomeTags.IS_RIVER) ? 0x5A86B8 : b.is(BiomeTags.IS_MOUNTAIN) ? 0x9A9A98
					: b.is(BiomeTags.IS_BEACH) || b.value().getBaseTemperature() > 1.5 ? 0xD8CC98 : b.is(BiomeTags.IS_FOREST) || b.is(BiomeTags.IS_TAIGA) ? 0x6E8E5A : 0x9DB57C);
		}

		long start = System.nanoTime();
		List<Sites.Site> begin = sites.start();
		long first = System.nanoTime() - start;
		Set<Sites.Site> all = new LinkedHashSet<>();
		start = System.nanoTime();

		for (int z = mz - half; z < mz + half; z += 16) {
			for (int x = mx - half; x < mx + half; x += 16) {
				all.addAll(sites.within(x, z, x + 15, z + 15));
			}
		}

		long time = System.nanoTime() - start;
		int chunks = (2 * half / 16) * (2 * half / 16);
		start = System.nanoTime();

		for (int z = mz - half; z < mz + half; z += 16) {
			for (int x = mx - half; x < mx + half; x += 16) {
				all.addAll(sites.within(x, z, x + 15, z + 15));
			}
		}

		long again = System.nanoTime() - start;
		System.out.printf("MAP seed %d: %d fields; the first four took %.1f ms, the rest %.1f us a chunk, asked again %.1f us a chunk; of %d patches %d were left out%n", seed, all.size(), first / 1e6,
				time / 1e3 / chunks, again / 1e3 / chunks, sites.land.patches(-1000, -1000, 1000, 1000).size(),
				sites.land.patches(-1000, -1000, 1000, 1000).size() - all.size());

		for (Sites.Site s : all) {
			int px = (Scale.block(s.x()) - mx + half) / step;
			int pz = (Scale.block(s.z()) - mz + half) / step;
			int r = Scale.block(s.patch().reach()) / step;

			for (int i = 0; i < (2 * r + 1) * (2 * r + 1); i++) {
				int x = i % (2 * r + 1) - r;
				int z = i / (2 * r + 1) - r;

				if (x * x + z * z <= r * r && px + x >= 0 && pz + z >= 0 && px + x < image.getWidth() && pz + z < image.getHeight()) {
					image.setRGB(px + x, pz + z, x * x + z * z > (r - 1.5) * (r - 1.5) ? begin.contains(s) ? 0xFFFFFF : 0x202020
							: new int[] {0xC0392B, 0xE67E22, 0x111111, 0xF2E9CE, 0x2ECC40, 0x7D3C98}[s.patch().ore().ordinal()]);
				}
			}
		}

		ImageIO.write(image, "png", new File(to));
	}
}
