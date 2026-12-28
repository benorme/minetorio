package dev.throughput.world;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import dev.throughput.nat.Land;
import dev.throughput.nat.NativeWorld;
import java.awt.image.BufferedImage;
import java.io.File;
import java.io.IOException;
import java.nio.file.Path;
import java.util.ArrayList;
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
	private static final ChunkGenerator LAND = VANILLA.lookupOrThrow(Registries.WORLD_PRESET).getOrThrow(WorldPresets.NORMAL).value().createWorldDimensions()
			.get(LevelStem.OVERWORLD).orElseThrow().generator();
	private static final LevelHeightAccessor HEIGHT = LevelHeightAccessor.create(-64, 384);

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

	private static ChunkGeneratorStructureState state(long seed) {
		RandomState random = RandomState.createForGenerator(VANILLA.lookupOrThrow(Registries.NOISE), seed, LAND, HEIGHT);
		return LAND.createState(VANILLA.lookupOrThrow(Registries.STRUCTURE_SET), random, seed);
	}

	private static Sites sites(long seed) {
		return new Sites(LAND, state(seed), HEIGHT);
	}

	@Test
	void everyWorldBeginsWithFourFields() {
		for (long seed = 1; seed <= 12; seed++) {
			ChunkGeneratorStructureState state = state(seed);
			List<Sites.Site> start = new Sites(LAND, state, HEIGHT).start();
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
		Sites sites = new Sites(LAND, state, HEIGHT);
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
