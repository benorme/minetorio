package dev.throughput.world;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import dev.throughput.Throughput;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Stream;
import net.minecraft.SharedConstants;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.Identifier;
import net.minecraft.resources.ResourceKey;
import net.minecraft.server.Bootstrap;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.saveddata.WeatherData;
import org.junit.jupiter.api.Test;

/** The server has one weather. Our worlds follow it and leave its pace alone. */
class WeatherTest {
	static {
		SharedConstants.tryDetectVersion();
		Bootstrap.bootStrap();
	}

	/** Every world the mod brings, from its own files, so that a new one is not forgotten. */
	private static List<ResourceKey<Level>> ours() throws IOException {
		try (Stream<Path> files = Files.list(Path.of("src/main/resources/data/throughput/dimension"))) {
			return files.map(f -> ResourceKey.create(Registries.DIMENSION,
					Identifier.fromNamespaceAndPath(Throughput.MOD_ID, f.getFileName().toString().replace(".json", "")))).toList();
		}
	}

	@Test
	void aMinuteOfWeatherTakesAMinute() throws IOException {
		List<ResourceKey<Level>> levels = new ArrayList<>(ours());
		assertEquals(33, levels.size());
		levels.add(Level.OVERWORLD);
		WeatherData weather = new WeatherData(24000, 0, 0, false, false);

		for (int tick = 0; tick < 1200; tick++) {
			for (ResourceKey<Level> level : levels) {
				// What the game does for each level, unless the mixin takes its place.
				if (!Weather.own(level)) {
					weather.setClearWeatherTime(weather.getClearWeatherTime() - 1);
				}
			}
		}

		assertEquals(24000 - 1200, weather.getClearWeatherTime());
		assertFalse(Weather.own(Level.NETHER));
	}

	private static float after(float rain, boolean raining, Planet planet) {
		for (int i = 0; i < 200; i++) {
			rain = Weather.next(rain, raining, Weather.most(planet));
		}

		return rain;
	}

	@Test
	void rainIsLightWhereThereIsAny() {
		for (Planet p : Planet.values()) {
			assertEquals(Weather.most(p), after(0, true, p));
			assertEquals(0, after(1, false, p));
			assertTrue(Weather.next(1, true, Weather.most(p)) <= 0.6f, "a level loaded in a storm is not dark for a moment");
		}

		// Below 0.2 the game does not call it rain.
		assertTrue(Weather.most(Planet.GREEN) > 0.2f && Weather.most(Planet.SPORES) > 0.2f);

		for (Planet p : List.of(Planet.VOLCANIC, Planet.STORMY, Planet.FROZEN, Planet.SPACE)) {
			assertEquals(0, after(1, true, p));
		}
	}

	@Test
	void whatGrowsGoesUnderAFloorAndWhatIsBuiltDoesNot() {
		for (String name : Ground.names()) {
			if (Ground.named(name).growth() != null) {
				for (BlockState s : Ground.named(name).growth().plants()) {
					assertTrue(WorldSync.grows(s), name + ": " + s);
				}
			}
		}

		for (var b : List.of(Blocks.SHORT_GRASS, Blocks.TALL_GRASS, Blocks.POPPY, Blocks.DEAD_BUSH, Blocks.FERN, Blocks.OAK_SAPLING, Blocks.MOSS_CARPET, Blocks.BROWN_MUSHROOM)) {
			assertTrue(WorldSync.grows(b.defaultBlockState()), b.toString());
		}

		for (var b : List.of(Blocks.AIR, Blocks.STONE, Blocks.OAK_PLANKS, Blocks.TORCH, Blocks.WATER, Blocks.CHEST, Blocks.RAIL, Blocks.LEVER)) {
			assertFalse(WorldSync.grows(b.defaultBlockState()), b.toString());
		}
	}
}
