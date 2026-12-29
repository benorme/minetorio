package dev.throughput.world;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.google.gson.JsonElement;
import com.google.gson.JsonParser;
import com.mojang.serialization.JsonOps;
import dev.throughput.nat.Land;
import dev.throughput.nat.Layout;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import net.minecraft.SharedConstants;
import net.minecraft.server.Bootstrap;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/** A world goes on with the numbers its land was begun with, and a new one takes the newest. */
class GenerationTest {
	private static final long SEED = 77_000;

	@BeforeAll
	static void start() {
		SharedConstants.tryDetectVersion();
		Bootstrap.bootStrap();
	}

	private static FactoryLand.Plenty read(JsonElement land) {
		return FactoryLand.Plenty.CODEC.parse(JsonOps.INSTANCE, land).getOrThrow();
	}

	/** What the generator of a flat world kept before there were generations: nothing, or what somebody had set. */
	@Test
	void aFlatWorldThatDoesNotSayIsOfTheFirst() {
		for (String kept : new String[] {"{}", "{\"water\": {\"size\": 512}}"}) {
			FactoryLand.Plenty p = read(JsonParser.parseString(kept));
			assertEquals(0, p.generation());
			assertEquals(0, p.of(SEED).generation());
			// And it stays so when Minecraft writes it down again.
			assertEquals(p, read(FactoryLand.Plenty.CODEC.encodeStart(JsonOps.INSTANCE, p).getOrThrow()));
		}

		assertFalse(FactoryLand.Plenty.CODEC.parse(JsonOps.INSTANCE, JsonParser.parseString("{\"generation\": " + (Layout.LAND_NEWEST + 1) + "}")).isSuccess(),
				"land of a generation yet to come is not made up with older numbers");
	}

	@Test
	void aNewFlatWorldIsOfTheNewest() throws IOException {
		try (InputStream in = GenerationTest.class.getResourceAsStream("/data/throughput/worldgen/world_preset/factory.json")) {
			JsonElement land = JsonParser.parseString(new String(in.readAllBytes(), StandardCharsets.UTF_8)).getAsJsonObject().getAsJsonObject("dimensions")
					.getAsJsonObject("minecraft:overworld").getAsJsonObject("generator").get("land");
			assertEquals(FactoryLand.Plenty.USUAL, read(land));
			assertEquals(Layout.LAND_NEWEST, read(land).generation());
		}
	}

	@Test
	void aWorldWithFieldsKeepsItsOwn(@TempDir Path world) throws IOException {
		Files.createDirectories(world.resolve("throughput"));
		Files.writeString(world.resolve("throughput").resolve("world.json"), "{\"kind\": \"FIELDS\", \"played\": 0, \"copied\": 0}");
		assertEquals(new WorldKind(WorldKind.Kind.FIELDS, null, 0, 0, 0), WorldKind.read(world));
		WorldKind made = WorldKind.of(WorldKind.Kind.FIELDS);
		assertEquals(Layout.LAND_NEWEST, made.land());
		made.write(world);
		assertEquals(made, WorldKind.read(world));
	}

	/** The core, asked from here, makes other land for the two, and the same for each whenever it is asked. */
	@Test
	void theCoreIsTold() {
		Land.Settings now = Land.Settings.usual(SEED);
		assertEquals(Layout.LAND_NEWEST, now.generation());
		assertEquals(0, Sites.settings(SEED, 0).generation());
		assertTrue(new Land(now.of(0)).patches(-400, -400, 400, 400).size() >= 4);
		assertEquals(new Land(now.of(0)).patches(-400, -400, 400, 400), new Land(now.of(0)).patches(-400, -400, 400, 400));
		assertNotEquals(new Land(now.of(0)).patches(-400, -400, 400, 400), new Land(now).patches(-400, -400, 400, 400));
	}
}
